from fastapi import FastAPI, HTTPException, Query
from sqlalchemy import text
from .database import engine
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .tmdb import get_movie_images
import os
from starlette.middleware.sessions import SessionMiddleware
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import hmac
import secrets
from urllib.parse import urlencode
from fastapi.responses import RedirectResponse

class LoginRequiredMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request, call_next):

        public_paths = {
            "/api/login",
            "/api/register",
            "/api/me"
        }

        path = request.url.path

        # Cho phép ML Hub gọi các API phim
        api_key = os.getenv("MLHUB_API_KEY", "")
        client_key = request.headers.get("X-MLHub-Key", "")

        allowed = (
            path == "/api/movies"
            or path.startswith("/api/recommendations/")
            or path.startswith("/api/images/")
        )

        if (
            request.method == "GET"
            and allowed
            and api_key
            and hmac.compare_digest(
                client_key.encode(), api_key.encode()
            )
        ):
            return await call_next(request)

        # Người dùng bình thường vẫn cần đăng nhập
        if path.startswith("/api/") and path not in public_paths:

            if not request.session.get("user_id"):

                return JSONResponse(
                    status_code=401,
                    content={
                        "detail": "Vui lòng đăng nhập"
                    }
                )

        return await call_next(request)


app = FastAPI(title="MovieMatch")

app.add_middleware(LoginRequiredMiddleware)

app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ["SESSION_SECRET"],
    session_cookie="moviematch_session",
    max_age=86400 * 7,
    same_site="lax",
    https_only=os.getenv("RENDER", "").lower() == "true"
        or os.getenv("SESSION_HTTPS", "") == "1"
)
BASE_DIR = Path(__file__).resolve().parent

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)
# Trang chủ
@app.get("/")
def home():
    return FileResponse(BASE_DIR / "templates/index.html")

# Kiểm tra kết nối
@app.get("/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))

    return {"status": "ok"}


# Tìm kiếm phim
@app.get("/api/movies")
def search_movies(q: str = "", genre: str = ""):
    with engine.connect() as conn:
        result = conn.execute(
            text("""
                SELECT * FROM movies
                WHERE title ILIKE :name
                AND (
                    :genre = ''
                    OR :genre = ANY(string_to_array(genres, '|'))
                )
                ORDER BY rating_count DESC
                LIMIT 24
            """),
            {
                "name": f"%{q}%",
                "genre": genre
            }
        )

        return [dict(row) for row in result.mappings()]

# Gợi ý phim tương đồng
@app.get("/api/recommendations/{movie_id}")
def recommend_movies(
    movie_id: int,
    limit: int = Query(20, ge=1, le=20)
):
    with engine.connect() as conn:
        movie = conn.execute(
            text("SELECT movie_id FROM movies WHERE movie_id = :id"),
            {"id": movie_id}
        ).first()

        if movie is None:
            raise HTTPException(
                status_code=404,
                detail="Không tìm thấy phim"
            )

        result = conn.execute(
            text("""
                SELECT
                    m.movie_id,
                    m.title,
                    m.genres,
                    m.average_rating,
                    m.rating_count,
                    s.similarity,
                    s.common_raters,
                    s.rank
                FROM movie_similarities s
                JOIN movies m
                    ON s.similar_movie_id = m.movie_id
                WHERE s.movie_id = :id
                ORDER BY s.rank
                LIMIT :limit
            """),
            {"id": movie_id, "limit": limit}
        )

        return [dict(row) for row in result.mappings()]
@app.get("/api/images/{movie_id}")
def movie_images(movie_id: int):
    try:
        return get_movie_images(movie_id)
    except Exception:
        return {}

from .extras import router
app.include_router(router)
import os
import httpx
from typing import Literal


@app.get("/api/finder")
def movie_finder(
    genre: str = "",
    year: int = Query(0, ge=0, le=2026),
    media_type: Literal["movie", "tv", "all"] = "all"
):
    api_key = os.getenv("TMDB_API_KEY")

    if not api_key:
        raise HTTPException(503, "Chưa cấu hình TMDB API Key")

    # Mã thể loại phim điện ảnh và phim bộ
    genres = {
        "movie": {
            "Action": 28,
            "Romance": 10749,
            "Animation": 16,
            "Comedy": 35,
            "Horror": 27,
            "Sci-Fi": 878,
            "Drama": 18,
            "Crime": 80,
            "Mystery": 964,
            "Adventure": 12,
            "Fantasy": 14
        },
        "tv": {
            "Action": 10759,
            "Animation": 16,
            "Comedy": 35,
            "Sci-Fi": 10765,
            "Drama": 18,
            "Crime": 80,
            "Mystery": 964,
            "Adventure": 10759,
            "Fantasy": 10765
        }
    }

    types = ["movie", "tv"] if media_type == "all" else [media_type]
    selected = [g for g in genre.split(",") if g]
    results = []

    # Liên kết phim TMDB với MovieLens
    from .tmdb import LINKS

    movie_links = {
        tmdb_id: movie_id
        for movie_id, tmdb_id in LINKS.items()
    }

    with httpx.Client(timeout=15) as client:

        for kind in types:

            # Bỏ qua loại phim không hỗ trợ thể loại đã chọn
            if selected and not all(
                g in genres[kind] for g in selected
            ):
                continue

            params = {
                "api_key": api_key,
                "language": "vi-VN",
                "sort_by": "popularity.desc",
                "include_adult": "false",
                "page": 1
            }

            if selected:
                params["with_genres"] = ",".join(
                    str(genre_id) for genre_id in sorted({
                        genres[kind][g] for g in selected
                    })
                )

            if year:
                year_key = (
                    "primary_release_year"
                    if kind == "movie"
                    else "first_air_date_year"
                )

                params[year_key] = year

            try:
                response = client.get(
                    f"https://api.themoviedb.org/3/discover/{kind}",
                    params=params
                )

                response.raise_for_status()

            except httpx.HTTPError:
                raise HTTPException(
                    502, "Không thể kết nối TMDB"
                )

            for item in response.json().get("results", []):

                poster = item.get("poster_path")

                results.append({
                    "id": item["id"],
                    "movie_id": (
                        movie_links.get(item["id"])
                        if kind == "movie" else None
                    ),
                    "title": item.get("title") or item.get("name"),
                    "overview": item.get("overview"),
                    "type": kind,
                    "date": (
                        item.get("release_date") or
                        item.get("first_air_date") or ""
                    ),
                    "rating": item.get("vote_average", 0),
                    "popularity": item.get("popularity", 0),
                    "poster": (
                        f"https://image.tmdb.org/t/p/w500{poster}"
                        if poster else None
                    )
                })

    results.sort(
        key=lambda x: x["popularity"],
        reverse=True
    )

    return results[:20]
    # =========================
# SSO - ML HUB
# =========================

MLHUB_URL = "https://mlhub-da4-app.onrender.com"


@app.get("/sso/start")
def sso_start(request: Request):

    state = secrets.token_urlsafe(32)

    request.session["sso_state"] = state

    params = urlencode({
        "state": state
    })

    return RedirectResponse(
        MLHUB_URL + "/sso/authorize/da4?" + params,
        status_code=303,
        headers={"Cache-Control": "no-store"}
    )


@app.get("/sso/callback")
async def sso_callback(
    code: str,
    state: str,
    request: Request
):

    saved_state = request.session.pop(
        "sso_state", None
    )

    if not saved_state or not secrets.compare_digest(
        saved_state.encode(), state.encode()
    ):
        raise HTTPException(
            403, "Phiên xác thực không hợp lệ"
        )

    client_secret = os.getenv("SSO_DA4_SECRET")

    if not client_secret:
        raise HTTPException(
            503, "Chưa cấu hình SSO"
        )

    try:

        async with httpx.AsyncClient(timeout=60) as client:

            response = await client.post(
                MLHUB_URL + "/api/sso/verify",
                json={
                    "code": code,
                    "project": "da4",
                    "client_secret": client_secret
                }
            )

            response.raise_for_status()
            data = response.json()

    except httpx.HTTPError:
        raise HTTPException(
            401, "Không thể xác thực từ ML Hub"
        )

    username = data.get("username")

    if not data.get("success") or not username:
        raise HTTPException(
            401, "Tài khoản không hợp lệ"
        )

    request.session.clear()

    request.session["user_id"] = "sso:" + username
    request.session["username"] = username

    return RedirectResponse(
        "/",
        status_code=303,
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer"
        }
    )