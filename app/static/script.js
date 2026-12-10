
const movieGrid = document.getElementById("movies");
const resultGrid = document.getElementById("results");
const searchForm = document.getElementById("search-form");

const categories = [
    ["✦ Phổ biến", ""],
    ["⚔ Hành động", "Action"],
    ["♡ Lãng mạn", "Romance"],
    ["✧ Hoạt hình", "Animation"],
    ["♬ Hài hước", "Comedy"],
    ["◈ Kinh dị", "Horror"],
    ["◎ Viễn tưởng", "Sci-Fi"]
];

let activeGenre = "";
let searchVersion = 0;
let recommendationVersion = 0;

// Gọi API
async function getData(url) {
    const response = await fetch(url);

    if (!response.ok) {
        throw new Error("Không thể tải dữ liệu");
    }

    return response.json();
}

// Tạo thẻ phim
function createCard(movie) {
    const card = document.createElement("button");
    card.className = "movie-card";
    card.type = "button";

    const poster = document.createElement("div");
    poster.className = "poster";

    const number = document.createElement("span");
    number.className = "number";
    number.textContent = "MOVIEMATCH / " + movie.movie_id;

    const name = document.createElement("strong");
    name.textContent = movie.title;

    poster.append(number, name);

    // Lấy poster thật từ TMDB
    getData("/api/images/" + movie.movie_id)
        .then(data => {
            if (data.poster) {
                const image = document.createElement("img");

                image.alt = movie.title;

                image.onload = () => {
                    poster.replaceChildren(image);
                };

                image.src = data.poster;
            }
        })
        .catch(() => {});

    // Hiệu ứng poster 3D
    poster.addEventListener("mousemove", event => {
        const rect = poster.getBoundingClientRect();

        const x = (event.clientX - rect.left) / rect.width - 0.5;
        const y = (event.clientY - rect.top) / rect.height - 0.5;

        poster.style.transform =
            `perspective(900px)
             rotateX(${-y * 12}deg)
             rotateY(${x * 12}deg)
             scale(1.04)`;
    });

    poster.addEventListener("mouseleave", () => {
        poster.style.transform = "";
    });

    // Tên phim
    const title = document.createElement("h3");
    title.textContent = movie.title;

    // Điểm đánh giá
    const meta = document.createElement("div");
    meta.className = "meta";
    meta.textContent =
        "★ " + Number(movie.average_rating).toFixed(1) +
        " · " + movie.rating_count + " đánh giá";

    card.append(poster, title, meta);

    // Điểm tương đồng
    if (movie.similarity !== undefined) {
        const similarity = document.createElement("div");
        similarity.className = "similarity";

        similarity.textContent =
            "Tương đồng: " + Number(movie.similarity).toFixed(4) +
            " · " + movie.common_raters + " người đánh giá chung · Top " + movie.rank + " · Xu hướng đánh giá tương đồng";

        card.append(similarity);
    }

    card.addEventListener("click", () => {
    openDetail(movie);
});
    return card;
}

// Hiển thị danh sách phim
function renderMovies(movies, container) {
    container.replaceChildren();

    if (!movies || !movies.length) {
        container.textContent = "Không tìm thấy phim phù hợp.";
        return;
    }

    movies.forEach((movie, index) => {
        const card = createCard(movie);

        card.style.animationDelay = `${index * 50}ms`;

        container.appendChild(card);
    });
}

// Tìm kiếm và lọc phim
async function loadMovies(query = "") {
    const version = ++searchVersion;

    movieGrid.textContent = "Đang tải...";

    try {
        const movies = await getData(
            "/api/movies?q=" + encodeURIComponent(query) +
            "&genre=" + encodeURIComponent(activeGenre)
        );

        if (version !== searchVersion) return;

        renderMovies(movies, movieGrid);

    } catch (error) {
        if (version === searchVersion) {
            movieGrid.textContent = error.message;
        }
    }
}

// Gợi ý phim tương đồng
async function recommend(movie) {
    selectedMovie = movie;
    clearAnalysis();
    const version = ++recommendationVersion;

    const section = document.getElementById("recommendations");
    section.hidden = false;

    document.getElementById("selected-title").textContent =
        "Gợi ý từ " + movie.title;

    document.getElementById("selected-info").textContent =
        movie.genres;

    resultGrid.textContent = "Đang tìm phim tương đồng...";

    section.scrollIntoView({ behavior: "smooth" });

    // Đổi ảnh nền theo phim được chọn
    // Giữ ảnh nền hiện tại nếu phim không có backdrop.

    getData("/api/images/" + movie.movie_id)
        .then(data => {
            if (version !== recommendationVersion) return;

            if (data.backdrop) {
                document.body.style.backgroundImage =
                    `linear-gradient(
                        120deg,
                        rgba(22, 45, 65, 0.8),
                        rgba(80, 100, 120, 0.7)
                    ), url("${data.backdrop}")`;
            }
        })
        .catch(() => {});

    // Lấy kết quả từ mô hình
    try {
        const results = await getData(
            "/api/recommendations/" + movie.movie_id + "?limit=" + document.getElementById("top-k").value
        );

        if (version !== recommendationVersion) return;

        renderMovies(results, resultGrid);
        showAnalysis(movie, results, version);

    } catch (error) {
        if (version === recommendationVersion) {
            resultGrid.textContent = error.message;
        }
    }
}

// Tạo các nút thể loại
categories.forEach(([label, genre], index) => {
    const button = document.createElement("button");

    button.className = "category";
    button.type = "button";
    button.textContent = label;

    if (index === 0) {
        button.classList.add("active");
    }

    button.addEventListener("click", () => {
        activeGenre = genre;

        document.querySelectorAll(".category").forEach(b => {
            b.classList.remove("active");
        });

        button.classList.add("active");

        document.getElementById("section-title").textContent =
            genre ? label : "Khám phá phim";

        loadMovies(document.getElementById("search").value);
    });

    document.getElementById("categories").appendChild(button);
});

// Tìm kiếm phim
searchForm.addEventListener("submit", event => {
    event.preventDefault();

    loadMovies(document.getElementById("search").value);
});

// Tải ảnh banner
async function loadBanner(selector, movieId) {
    try {
        const data = await getData(
            "/api/images/" + movieId
        );

        if (data.backdrop) {
            document.querySelector(selector).style.backgroundImage =
                `linear-gradient(
                    90deg,
                    rgba(10, 30, 50, .9),
                    rgba(10, 30, 50, .15)
                ), url("${data.backdrop}")`;
        }
    } catch (error) {
        console.log("Không tải được banner");
    }
}

// Khởi tạo trang
loadMovies();
loadBanner(".primary", 109487);
loadBanner(".secondary", 1);
getData("/api/images/109487").then(d => { if(d.backdrop && recommendationVersion===0) document.body.style.backgroundImage = `linear-gradient(120deg,#162d4180,#50647866),url("${d.backdrop}")`; }).catch(()=>{});
