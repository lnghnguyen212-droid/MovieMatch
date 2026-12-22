import csv
import json
from collections import Counter
from pathlib import Path

from fastapi import APIRouter, HTTPException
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


@router.get("/library")
@router.post("/library")
@router.get("/personal")
def restricted():
    raise HTTPException(403, "Thư viện và gợi ý cá nhân chỉ có trên bản đầy đủ.")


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
