import csv
import json
import secrets
import re
from pwdlib import PasswordHash
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from .database import engine
from .tmdb import get_movie_images

router = APIRouter(prefix="/api")
ROOT = Path(__file__).resolve().parents[1]


def rows(sql, params=None):
    with engine.connect() as conn:
        return [dict(r) for r in conn.execute(text(sql), params or {}).mappings()]


@router.get("/detail/{movie_id}")
def detail(movie_id: int):
    result = rows("SELECT * FROM movies WHERE movie_id=:id", {"id": movie_id})
    if not result:
        raise HTTPException(404, "Không tìm thấy phim")
    try:
        result[0].update(get_movie_images(movie_id))
    except Exception:
        pass
    return result[0]


@router.get("/random")
def random_movie():
    result = rows("""SELECT m.* FROM movies m WHERE EXISTS
        (SELECT 1 FROM movie_similarities s WHERE s.movie_id=m.movie_id)
        ORDER BY random() LIMIT 1""")
    if not result:
        raise HTTPException(404, "Chưa có phim")
    return result[0]


def profile(request, response):

    user_id = request.session.get("user_id")

    if user_id:
        key = f"user_{user_id}"
    else:
        key = request.cookies.get("mm_profile", "")

        if len(key) != 64 or any(
            c not in "0123456789abcdef" for c in key
        ):
            key = secrets.token_hex(32)

            response.set_cookie(
                "mm_profile",
                key,
                httponly=True,
                samesite="lax",
                secure=request.url.scheme == "https",
                max_age=31536000
            )

    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS movie_profiles (
                profile TEXT NOT NULL,
                movie_id INTEGER REFERENCES movies(movie_id),
                favorite BOOLEAN NOT NULL DEFAULT FALSE,
                watchlist BOOLEAN NOT NULL DEFAULT FALSE,
                rating SMALLINT CHECK(rating BETWEEN 1 AND 5),
                visited TIMESTAMPTZ,
                PRIMARY KEY(profile, movie_id)
            )
        """))

    return key


class Update(BaseModel):
    movie_id: int
    favorite: bool | None = None
    watchlist: bool | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    visit: bool = False


@router.get("/library")
def library(request: Request, response: Response):
    key = profile(request, response)
    return rows("""SELECT m.*,p.favorite,p.watchlist,p.rating,p.visited
        FROM movie_profiles p JOIN movies m USING(movie_id)
        WHERE p.profile=:p ORDER BY p.visited DESC NULLS LAST""", {"p": key})


@router.post("/library")
def update_library(data: Update, request: Request, response: Response):
    key = profile(request, response)
    with engine.begin() as conn:
        if not conn.execute(text("SELECT 1 FROM movies WHERE movie_id=:id"), {"id":data.movie_id}).first():
            raise HTTPException(404, "Không tìm thấy phim")
        conn.execute(text("""INSERT INTO movie_profiles(profile,movie_id)
            VALUES (:p,:id) ON CONFLICT DO NOTHING"""), {"p":key,"id":data.movie_id})
        for field in ("favorite","watchlist","rating"):
            if field in data.model_fields_set:
                if field != "rating" and getattr(data,field) is None:
                    continue
                conn.execute(text(f"UPDATE movie_profiles SET {field}=:v WHERE profile=:p AND movie_id=:id"),
                             {"v":getattr(data,field),"p":key,"id":data.movie_id})
        if data.visit:
            conn.execute(text("UPDATE movie_profiles SET visited=now() WHERE profile=:p AND movie_id=:id"),
                         {"p":key,"id":data.movie_id})
    return {"status":"ok"}


@router.get("/personal")
def personal(request: Request, response: Response):
    key = profile(request,response)
    return rows("""SELECT m.*, SUM(s.similarity * (p.rating-3)) AS personal_score,
        COUNT(*) AS matched_movies
        FROM movie_profiles p JOIN movie_similarities s ON p.movie_id=s.movie_id
        JOIN movies m ON m.movie_id=s.similar_movie_id
        WHERE p.profile=:p AND p.rating IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM movie_profiles a WHERE a.profile=:p
            AND a.movie_id=m.movie_id AND a.rating IS NOT NULL)
        GROUP BY m.movie_id,m.title,m.genres,m.average_rating,m.rating_count
        HAVING SUM(s.similarity * (p.rating-3))>0
        ORDER BY personal_score DESC LIMIT 20""", {"p":key})


@router.get("/stats")
def stats():
    totals = rows("SELECT COUNT(*) AS movies, SUM(rating_count) AS ratings FROM movies")[0]
    genres = rows("""SELECT genre AS label, COUNT(*) AS value FROM movies,
        unnest(string_to_array(genres,'|')) genre GROUP BY genre ORDER BY value DESC""")
    popular = rows("SELECT title AS label,rating_count AS value FROM movies ORDER BY rating_count DESC LIMIT 10")
    ratings = Counter()
    users = set()
    path = ROOT / "data/ml-latest-small/ratings.csv"
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                ratings[float(r["rating"])] += 1
                users.add(r["userId"])
    return {"totals":totals,"genres":genres,"popular":popular,
            "ratings":[{"label":str(k),"value":v} for k,v in sorted(ratings.items())],
            "users":len(users) if path.exists() else None}


@router.get("/matrix/{movie_id}")
def matrix(movie_id:int):
    ids = [movie_id]+[r["similar_movie_id"] for r in rows(
        "SELECT similar_movie_id FROM movie_similarities WHERE movie_id=:id ORDER BY rank LIMIT 7",{"id":movie_id})]
    films = rows("SELECT movie_id,title FROM movies WHERE movie_id=ANY(:ids)",{"ids":ids})
    names = {r["movie_id"]:r["title"] for r in films}
    pairs = rows("SELECT movie_id,similar_movie_id,similarity FROM movie_similarities WHERE movie_id=ANY(:ids) AND similar_movie_id=ANY(:ids)",{"ids":ids})
    lookup = {(r["movie_id"],r["similar_movie_id"]):r["similarity"] for r in pairs}
    return {"labels":[names.get(i,str(i)) for i in ids],
            "values":[[1 if i==j else lookup.get((i,j)) for j in ids] for i in ids]}


@router.get("/evaluation")
def evaluation():
    file = ROOT / "data/evaluation.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"status":"pending"}
# =========================
# ĐĂNG NHẬP VÀ ĐĂNG KÝ
# =========================

password_hasher = PasswordHash.recommended()


class Account(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)


def init_accounts():
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS mm_users (
                id BIGSERIAL PRIMARY KEY,
                username VARCHAR(32) UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            )
        """))


@router.post("/register")
def register(data: Account):

    init_accounts()

    username = data.username.strip().lower()

    if not re.fullmatch(r"[a-z0-9_]{3,32}", username):
        raise HTTPException(
            400, "Tên tài khoản không hợp lệ"
        )

    hashed = password_hasher.hash(data.password)

    with engine.begin() as conn:
        user = conn.execute(
            text("""
                INSERT INTO mm_users (username, password_hash)
                VALUES (:username, :password)
                ON CONFLICT (username) DO NOTHING
                RETURNING id
            """),
            {
                "username": username,
                "password": hashed
            }
        ).first()

        if user is None:
            raise HTTPException(
                409, "Tên tài khoản đã tồn tại"
            )

    return {"message": "Đăng ký thành công"}


@router.post("/login")
def login(data: Account, request: Request):

    init_accounts()

    result = rows("""
        SELECT id, username, password_hash
        FROM mm_users
        WHERE username = :username
    """, {
        "username": data.username.strip().lower()
    })

    if not result:
        raise HTTPException(
            401, "Sai tài khoản hoặc mật khẩu"
        )

    user = result[0]

    if not password_hasher.verify(
        data.password, user["password_hash"]
    ):
        raise HTTPException(
            401, "Sai tài khoản hoặc mật khẩu"
        )

    request.session.clear()
    request.session["user_id"] = user["id"]
    request.session["username"] = user["username"]

    return {
        "message": "Đăng nhập thành công",
        "username": user["username"]
    }


@router.get("/me")
def current_user(request: Request):

    return {
        "logged_in": bool(request.session.get("user_id")),
        "username": request.session.get("username")
    }


@router.post("/logout")
def logout(request: Request):

    request.session.clear()

    return {"message": "Đã đăng xuất"}