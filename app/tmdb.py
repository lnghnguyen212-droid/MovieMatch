import os
import csv
import httpx

from pathlib import Path
from functools import lru_cache
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("TMDB_API_KEY")

ROOT = Path(__file__).resolve().parents[1]
LINKS = {}


if (ROOT / "data/ml-latest-small/links.csv").exists():
    with open(
    ROOT / "data/ml-latest-small/links.csv",
    encoding="utf-8"
) as file:

        for row in csv.DictReader(file):
            if row["tmdbId"]:
                LINKS[int(row["movieId"])] = int(row["tmdbId"])


@lru_cache(maxsize=2048)
def get_movie_images(movie_id):

    tmdb_id = LINKS.get(movie_id)

    if not tmdb_id or not API_KEY:
        return {}

    response = httpx.get(
        f"https://api.themoviedb.org/3/movie/{tmdb_id}",
        params={"api_key": API_KEY, "append_to_response": "credits,videos"},
        timeout=8
    )

    response.raise_for_status()
    data = response.json()

    poster = data.get("poster_path")
    backdrop = data.get("backdrop_path")

    return {
        "overview": data.get("overview"),
        "release_date": data.get("release_date"),
        "runtime": data.get("runtime"),
        "cast": [c["name"] for c in data.get("credits", {}).get("cast", [])[:6]],
        "trailer": next((v["key"] for v in data.get("videos", {}).get("results", []) if v.get("site") == "YouTube" and v.get("type") == "Trailer"), None),
        "poster": (
            f"https://image.tmdb.org/t/p/w500{poster}"
            if poster else None
        ),
        "backdrop": (
            f"https://image.tmdb.org/t/p/w1280{backdrop}"
            if backdrop else None
        )
    }