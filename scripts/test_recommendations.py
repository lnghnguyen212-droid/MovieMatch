import pandas as pd

movies = pd.read_csv("data/movies_ready.csv")
similarities = pd.read_csv("data/similarities_ready.csv")

name = input("Nhập tên phim: ")

# Tìm phim theo tên
found = movies[movies["title"].str.contains(
    name, case=False, regex=False, na=False
)]

if found.empty:
    print("Không tìm thấy phim!")

else:
    movie = found.iloc[0]

    print("\nPhim được chọn:", movie["title"])

    # Lấy kết quả gợi ý
    recommendations = similarities[
        similarities["movie_id"] == movie["movie_id"]
    ]

    result = recommendations.merge(
        movies,
        left_on="similar_movie_id",
        right_on="movie_id"
    )

    result = result.sort_values("rank")

    if result.empty:
        print("Phim này chưa có dữ liệu gợi ý.")

    else:
        print("\nDanh sách phim gợi ý:")
        print(result[[
            "rank",
            "title",
            "similarity",
            "common_raters"
        ]].to_string(index=False))