"""Đánh giá độc lập: chia theo user, giữ lại phim được thích cuối cùng."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.neighbors import NearestNeighbors

ROOT = Path(__file__).resolve().parents[1]
ratings = pd.read_csv(ROOT / "data/ml-latest-small/ratings.csv")
ratings = ratings.sort_values("timestamp")
# Giữ lại mỗi user một phim được đánh giá >=4; không dùng bản ghi đó khi fit.
liked = ratings[ratings.rating >= 4]
test = liked.groupby("userId").tail(1)
train = ratings.drop(test.index)
counts = train.groupby("movieId").size()
filtered = train[train.movieId.isin(counts[counts >= 10].index)].copy()
filtered["centered"] = filtered.rating - filtered.groupby("userId").rating.transform("mean")
i, movies = pd.factorize(filtered.movieId, sort=True)
j, users = pd.factorize(filtered.userId, sort=True)
shape = (len(movies), len(users))
matrix = csr_matrix((filtered.centered, (i,j)), shape=shape)
observed = csr_matrix((np.ones(len(i)), (i,j)), shape=shape)
knn = NearestNeighbors(metric="cosine", algorithm="brute", n_neighbors=min(61,len(movies))).fit(matrix)
dist, neighbors = knn.kneighbors(matrix)
edges = {}
for a, mid in enumerate(movies):
    candidates = []
    for d,b in zip(dist[a],neighbors[a]):
        if a == b: continue
        n = observed[a].multiply(observed[b]).sum()
        score = (1-d)*min(n/10,1)
        if n >= 3 and score > 0: candidates.append((int(movies[b]),float(score)))
    edges[int(mid)] = sorted(candidates,key=lambda x:-x[1])[:20]
history = {u:g for u,g in train.groupby("userId")}
hits = {k:0 for k in [5,10,20]}
eligible = 0
for row in test.itertuples():
    g = history.get(row.userId)
    if g is None: continue
    seen = set(g.movieId)
    scores = {}
    for r in g.itertuples():
        for mid,score in edges.get(r.movieId,[]):
            if mid not in seen: scores[mid] = scores.get(mid,0)+score*(r.rating-3)
    ranked = sorted((m for m in scores if scores[m]>0),key=lambda m:(-scores[m],m))
    eligible += 1
    for k in hits: hits[k] += int(row.movieId in ranked[:k])
metrics = [{"k":k,"precision":h/max(1,eligible)/k,"recall":h/max(1,eligible),"hit_rate":h/max(1,eligible)} for k,h in hits.items()]
out = {"status":"ok","protocol":f"Leave-one-positive-out: giữ 1 phim rating >=4 cuối cùng mỗi user; xây mô hình chỉ từ train. Xếp hạng cá nhân hóa từ rating train, bỏ phim đã xem; {eligible} user kiểm thử. Phim ngoài mô hình tính là miss. Recall và Hit Rate bằng nhau vì 1 phim test/user.","metrics":metrics,"users":eligible}
(ROOT/"data/evaluation.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(out,ensure_ascii=False,indent=2))
