import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.neighbors import NearestNeighbors

# 1. Đọc dữ liệu
movies = pd.read_csv("data/ml-latest-small/movies.csv")
ratings = pd.read_csv("data/ml-latest-small/ratings.csv")

# 2. Lọc phim có ít nhất 10 lượt đánh giá
counts = ratings.groupby("movieId").size()
valid_ids = counts[counts >= 10].index

filtered = ratings[ratings["movieId"].isin(valid_ids)].copy()

# 3. Chuẩn hóa điểm đánh giá
user_means = filtered.groupby("userId")["rating"].transform("mean")
filtered["centered"] = filtered["rating"] - user_means

# 4. Tạo ma trận thưa phim - người dùng
movie_codes, movie_ids = pd.factorize(filtered["movieId"], sort=True)
user_codes, user_ids = pd.factorize(filtered["userId"], sort=True)

matrix = csr_matrix(
    (filtered["centered"], (movie_codes, user_codes)),
    shape=(len(movie_ids), len(user_ids))
)

# Ma trận ghi nhận lượt đánh giá
observed = csr_matrix(
    (np.ones(len(filtered)), (movie_codes, user_codes)),
    shape=matrix.shape
)

# 5. Xây dựng mô hình KNN
model = NearestNeighbors(
    metric="cosine",
    algorithm="brute",
    n_neighbors=min(61, len(movie_ids)),
    n_jobs=-1
)

model.fit(matrix)

distances, indices = model.kneighbors(matrix)

# 6. Tính độ tương đồng và trọng số
results = []

for i, movie_id in enumerate(movie_ids):
    candidates = []

    for distance, j in zip(distances[i], indices[i]):
        if i == j:
            continue

        common = int(
            observed[i].multiply(observed[j]).sum()
        )

        if common < 3:
            continue

        similarity = 1 - distance
        similarity *= min(common / 10, 1)

        if similarity > 0:
            candidates.append(
                (movie_ids[j], similarity, common)
            )

    # Sắp xếp và lấy 20 phim tương đồng nhất
    candidates.sort(key=lambda x: x[1], reverse=True)

    for rank, (similar_id, score, common) in enumerate(
        candidates[:20], start=1
    ):
        results.append({
            "movie_id": movie_id,
            "similar_movie_id": similar_id,
            "similarity": round(score, 6),
            "common_raters": common,
            "rank": rank
        })

# 7. Lưu kết quả gợi ý
similarities = pd.DataFrame(results)
similarities.to_csv("data/similarities_ready.csv", index=False)

# 8. Thống kê thông tin phim
stats = ratings.groupby("movieId")["rating"].agg(
    average_rating="mean",
    rating_count="count"
).reset_index()

movies_ready = movies.merge(stats, on="movieId", how="left")
movies_ready = movies_ready.fillna(0)
movies_ready["rating_count"] = movies_ready["rating_count"].astype(int)
movies_ready = movies_ready.rename(columns={"movieId": "movie_id"})

movies_ready.to_csv("data/movies_ready.csv", index=False)

print("Xây dựng mô hình thành công!")
print("Số phim tham gia mô hình:", len(movie_ids))
print("Số kết quả gợi ý:", len(similarities))