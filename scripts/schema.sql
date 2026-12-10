CREATE TABLE IF NOT EXISTS movies (
    movie_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    genres TEXT,
    average_rating REAL,
    rating_count INTEGER
);

CREATE TABLE IF NOT EXISTS movie_similarities (
    movie_id INTEGER NOT NULL,
    similar_movie_id INTEGER NOT NULL,
    similarity REAL NOT NULL,
    common_raters SMALLINT NOT NULL,
    rank SMALLINT NOT NULL,

    PRIMARY KEY (movie_id, similar_movie_id),

    FOREIGN KEY (movie_id)
        REFERENCES movies(movie_id),

    FOREIGN KEY (similar_movie_id)
        REFERENCES movies(movie_id)
);