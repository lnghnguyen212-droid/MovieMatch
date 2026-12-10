import os
import psycopg
from pathlib import Path
from dotenv import load_dotenv

# 1. Đọc cấu hình kết nối
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")

# 2. Kết nối PostgreSQL
with psycopg.connect(DATABASE_URL) as conn:
    with conn.cursor() as cur:

        # 3. Tạo bảng từ schema.sql
        cur.execute(
            (ROOT / "scripts/schema.sql").read_text(
                encoding="utf-8"
            )
        )

        print("Tạo bảng thành công!")

        # 4. Nạp dữ liệu phim
        with open(ROOT / "data/movies_ready.csv", "rb") as file:
            with cur.copy("""
                COPY movies (
                    movie_id, title, genres,
                    average_rating, rating_count
                )
                FROM STDIN WITH CSV HEADER
            """) as copy:
                while chunk := file.read(65536):
                    copy.write(chunk)

        print("Đã nạp dữ liệu phim!")

        # 5. Nạp kết quả gợi ý
        with open(ROOT / "data/similarities_ready.csv", "rb") as file:
            with cur.copy("""
                COPY movie_similarities (
                    movie_id, similar_movie_id,
                    similarity, common_raters, rank
                )
                FROM STDIN WITH CSV HEADER
            """) as copy:
                while chunk := file.read(65536):
                    copy.write(chunk)

        print("Đã nạp kết quả gợi ý!")

    conn.commit()

print("Hoàn thành nạp dữ liệu vào PostgreSQL!")