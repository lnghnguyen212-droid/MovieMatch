const $ = id => document.getElementById(id);
let selectedMovie = null;
let libraryRows = [];
let libraryMode = "favorite";
let detailVersion = 0;
const dialog = $("detail-dialog");

function element(tag, text, className) {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    if (className) el.className = className;
    return el;
}
function action(label, fn) {
    const b = element("button",label,"extra-btn");
    b.type = "button";
    b.onclick = async () => {
        b.disabled = true;
        try { await fn(); } catch(e) { alert(e.message); }
        finally { b.disabled = false; }
    };
    return b;
}
async function update(data) {
    const r = await fetch("/api/library", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
    if (!r.ok) throw Error("Không lưu được dữ liệu");
    await refreshLibrary();
}
async function refreshLibrary() {
    libraryRows = await getData("/api/library");
    renderLibrary();
}
function renderLibrary() {
    const movies = libraryRows.filter(m => libraryMode==="history" ? m.visited : libraryMode==="rating" ? m.rating : m[libraryMode]);
    renderMovies(movies,$("library-grid"));
}
async function openDetail(movie) {
    const v=++detailVersion;
    const content=$("detail-content");
    content.replaceChildren(element("h2",movie.title),element("p","Đang tải chi tiết..."));
    if (!dialog.open) dialog.showModal();
    let detail=movie;
    try { detail=await getData("/api/detail/"+movie.movie_id); } catch(e) {}
    if(v!==detailVersion || !dialog.open) return;
    try { await refreshLibrary(); } catch(e) {}
    if(v!==detailVersion || !dialog.open) return;
    content.replaceChildren(element("h2",detail.title));
    if(detail.poster){
        const image=element("img"); image.src=detail.poster; image.alt=detail.title; image.className="detail-poster"; content.append(image);
    }
    content.append(element("p", [detail.genres,detail.release_date,detail.runtime ? detail.runtime+" phút":null,"★ "+Number(detail.average_rating).toFixed(1)].filter(Boolean).join(" · ")),
        element("p",detail.overview||"Chưa có nội dung từ TMDB."),
        element("p", "Diễn viên: "+(detail.cast?.join(", ")||"Chưa có thông tin")));
    const trailerKey = detail.trailer;
    const trailerSection = element("section", undefined, "trailer-section");
    trailerSection.style.clear = "both";
    trailerSection.style.margin = "18px 0";
    if (typeof trailerKey === "string" && /^[A-Za-z0-9_-]{11}$/.test(trailerKey)) {
        const watch = element("button", "▶ Xem trailer", "extra-btn");
        watch.type = "button";
        const note = element("p", "Trailer phát ngay trong MovieMatch. Một số video có thể bị giới hạn nhúng.");
        note.style.fontSize = "0.85rem";
        watch.onclick = () => {
            const iframe = document.createElement("iframe");
            iframe.title = "Trailer " + detail.title;
            iframe.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(trailerKey) + "?rel=0&playsinline=1";
            iframe.className = "trailer-player";
            Object.assign(iframe.style, {
                display: "block", width: "100%", aspectRatio: "16 / 9",
                height: "auto", border: "0", borderRadius: "16px"
            });
            iframe.setAttribute("sandbox", "allow-scripts allow-same-origin allow-presentation");
            iframe.setAttribute("allow", "autoplay; encrypted-media; fullscreen; picture-in-picture");
            iframe.referrerPolicy = "strict-origin-when-cross-origin";
            iframe.allowFullscreen = true;
            watch.replaceWith(iframe);
        };
        trailerSection.append(watch, note);
    } else {
        trailerSection.append(element("p", "Chưa có trailer để xem trên website."));
    }
    content.append(trailerSection);
    const controls=element("div",undefined,"extra-actions");
    controls.append(action("Gợi ý phim",()=>{dialog.close();return recommend(movie);}));
    for(const [field,label] of [["favorite","Yêu thích"],["watchlist","Xem sau"]]){
        const b=action(label,async()=>{
            const old=libraryRows.find(x=>x.movie_id===movie.movie_id);
            await update({movie_id:movie.movie_id,[field]:!old?.[field]});
            b.textContent=label+(libraryRows.find(x=>x.movie_id===movie.movie_id)?.[field]?" ✓":"");
        });
        if(libraryRows.find(x=>x.movie_id===movie.movie_id)?.[field]) b.textContent+=" ✓";
        controls.append(b);
    }
    const stars=element("select");stars.setAttribute("aria-label","Đánh giá phim");
    for(let n=0;n<=5;n++){const o=element("option",n?n+" sao":"Chưa đánh giá");o.value=n;stars.append(o);}
    stars.value=libraryRows.find(x=>x.movie_id===movie.movie_id)?.rating||0;
    controls.append(stars,action("Lưu đánh giá",()=>update({movie_id:movie.movie_id,rating:Number(stars.value)||null})));
    content.append(controls);
    try { await update({movie_id:movie.movie_id,visit:true}); } catch(e){content.append(element("p","Không lưu được lịch sử."));}
}
// Stop playback when leaving the detail dialog (including Escape).
dialog.addEventListener("close", () => {
    if (!dialog.open) {
        detailVersion++;
        $("detail-content").replaceChildren();
    }
});
if ($("detail-close")) {
    $("detail-close").onclick = () => dialog.close();
}

if ($("top-k")) {
    $("top-k").oninput = e => {
        if ($("k-value")) {
            $("k-value").value = e.target.value;
        }
    };

    $("top-k").onchange = () => {
        if (selectedMovie) recommend(selectedMovie);
    };
}
for(const [key,label] of [["favorite","Yêu thích"],["watchlist","Xem sau"],["rating","Đã đánh giá"],["history","Lịch sử"]]){
    $("library-tabs").append(action(label,()=>{libraryMode=key;renderLibrary();}));
}
$("personal-refresh").onclick=async()=>{
    try{
        const data=await getData("/api/personal");
        renderMovies(data,$("personal-grid"));
        if(!data.length)$("personal-grid").textContent="Hãy chấm 4–5 sao cho phim có kết quả gợi ý để bắt đầu.";
    }catch(e){$("personal-grid").textContent=e.message;}
};
function bars(id,data,format=x=>String(x)){
    const target=$(id);target.replaceChildren();
    const max=Math.max(1e-9,...data.map(x=>Number(x.value)));
    for(const item of data){
        const row=element("div",undefined,"bar-row");
        row.append(element("span",item.label),element("b",format(item.value)));
        const track=element("div",undefined,"bar-track"), fill=element("div",undefined,"bar-fill");
        fill.style.width=Math.max(0,Number(item.value)/max*100)+"%";track.append(fill);row.append(track);target.append(row);
    }
    if(!data.length)target.textContent="Chưa có dữ liệu.";
}
function clearAnalysis(){for(const id of ["similar-chart","network","matrix"])$(id).replaceChildren();}
function showAnalysis(movie,results,version){
    bars("similar-chart",results.map(m=>({label:m.title,value:m.similarity})),x=>Number(x).toFixed(4));
    const network=$("network"); network.replaceChildren();
    const ns="http://www.w3.org/2000/svg";
    const svg=document.createElementNS(ns,"svg");
    svg.setAttribute("viewBox","0 0 540 380");
    svg.setAttribute("role","img");
    svg.setAttribute("aria-label","Mạng lưới tương đồng của "+movie.title);
    function shape(tag,attrs,text){
        const el=document.createElementNS(ns,tag);
        Object.entries(attrs).forEach(([k,v])=>el.setAttribute(k,v));
        if(text!==undefined)el.textContent=text;
        svg.append(el);return el;
    }
    const nodes=results.slice(0,8).map((m,i,all)=>{
        const angle=2*Math.PI*i/all.length-Math.PI/2;
        return {m,x:270+205*Math.cos(angle),y:190+140*Math.sin(angle)};
    });
    nodes.forEach(({m,x,y})=>shape("line",{x1:270,y1:190,x2:x,y2:y,stroke:"#94d7ee","stroke-width":1+Number(m.similarity)*6}));
    shape("circle",{cx:270,cy:190,r:46,fill:"#34617a"});
    shape("text",{x:270,y:194,"text-anchor":"middle",fill:"white","font-size":12},"Phim gốc");
    nodes.forEach(({m,x,y},i)=>{
        shape("circle",{cx:x,cy:y,r:21,fill:"#28556d",stroke:"#94d7ee"});
        shape("text",{x,y:y+4,"text-anchor":"middle",fill:"white","font-size":12},String(i+1));
    });
    network.append(svg,element("p",movie.title));
    nodes.forEach(({m},i)=>network.append(action((i+1)+". "+m.title,()=>openDetail(m))));
    getData("/api/matrix/"+movie.movie_id).then(data=>{
        if(version!==recommendationVersion)return;
        const table=element("table",undefined,"matrix-table"), head=element("tr");head.append(element("th","Phim"));
        data.labels.forEach((n,i)=>head.append(element("th",String(i+1))));table.append(head);
        data.values.forEach((row,i)=>{
            const tr=element("tr");tr.append(element("th",(i+1)+". "+data.labels[i]));
            row.forEach(v=>{const td=element("td",v===null?"—":Number(v).toFixed(2));if(v!==null)td.style.backgroundColor="rgba(95,195,230,"+Math.max(.08,Number(v)*.7)+")";tr.append(td);});table.append(tr);
        });$("matrix").replaceChildren(table);
    }).catch(()=>{if(version===recommendationVersion)$("matrix").textContent="Không tải được ma trận.";});
}
getData("/api/stats").then(d=>{
    for(const [label,value] of [["Phim",d.totals.movies],["Đánh giá",d.totals.ratings],["Người dùng",d.users??"Chưa có CSV"]]){
        const box=element("div");box.append(element("strong",String(value)),element("span",label));$("live-stats").append(box);
    }
    bars("rating-chart",d.ratings);bars("genre-chart",d.genres);bars("popular-chart",d.popular);
}).catch(e=>{$("live-stats").textContent=e.message;});
if ($("evaluation")) getData("/api/evaluation").then(d=>{
    if(d.status==="pending"){$("evaluation").textContent="Chưa đánh giá. Chạy python scripts/evaluate_model.py để tạo kết quả.";return;}
    const box=$("evaluation");box.append(element("p",d.protocol));
    const table=element("table",undefined,"matrix-table");
    const head=element("tr");["K","Precision","Recall","Hit Rate"].forEach(x=>head.append(element("th",x)));table.append(head);
    d.metrics.forEach(m=>{const tr=element("tr");[m.k,m.precision.toFixed(4),m.recall.toFixed(4),m.hit_rate.toFixed(4)].forEach(x=>tr.append(element("td",String(x))));table.append(tr);});box.append(table);
}).catch(e=>{$("evaluation").textContent=e.message;});
refreshLibrary().catch(e=>{$("library-grid").textContent=e.message;});

// ===== MOVIE FINDER =====

const finderDialog = $("finder-dialog");

let finderGenres = new Set();
let finderType = "all";
let finderVersion = 0;

const finderOptions = [
    ["Action", "⚔ Hành động"],
    ["Romance", "♡ Tình cảm"],
    ["Animation", "✧ Hoạt hình"],
    ["Comedy", "☺ Hài hước"],
    ["Horror", "◈ Kinh dị"],
    ["Sci-Fi", "◎ Viễn tưởng"],
    ["Drama", "◉ Chính kịch"],
    ["Crime", "⌕ Tội phạm"],
    ["Mystery", "◇ Bí ẩn"],
    ["Adventure", "✦ Phiêu lưu"],
    ["Fantasy", "✧ Kỳ ảo"]
];

// Mở và đóng popup
if ($("surprise")) {
    $("surprise").onclick = () => {
        finderDialog.showModal();
    };
}

$("finder-close").onclick = () => {
    finderDialog.close();
};

// Tạo các lựa chọn thể loại
finderOptions.forEach(([value, label]) => {
    const button = document.createElement("button");

    button.textContent = label;

    button.onclick = () => {
        if (finderGenres.has(value)) {
            finderGenres.delete(value);
            button.classList.remove("active");
        } else {
            finderGenres.add(value);
            button.classList.add("active");
        }
    };

    $("finder-genres").appendChild(button);
});

// Tạo danh sách năm sản xuất
for (let year = 2026; year >= 1900; year--) {
    const option = document.createElement("option");

    option.value = year;
    option.textContent = year;

    $("finder-year").appendChild(option);
}

// Chọn phim bộ hoặc phim lẻ
document.querySelectorAll("#finder-types button")
    .forEach(button => {

        button.onclick = () => {

            finderType = button.dataset.type;

            document.querySelectorAll("#finder-types button")
                .forEach(b => b.classList.remove("active"));

            button.classList.add("active");
        };
    });

// Tìm phim
$("finder-submit").onclick = async () => {

    const version = ++finderVersion;
    const result = $("finder-results");
    const submit = $("finder-submit");

    result.textContent = "Đang tìm phim phù hợp...";
    submit.disabled = true;

    const params = new URLSearchParams({
        genre: [...finderGenres].join(","),
        year: $("finder-year").value,
        media_type: finderType
    });

    try {
        const movies = await getData(
            "/api/finder?" + params.toString()
        );

        if (version !== finderVersion) return;

        result.replaceChildren();

        if (!movies.length) {
            result.textContent =
                "Không tìm thấy phim phù hợp. Hãy thử thay đổi tiêu chí.";
            return;
        }

        movies.forEach((movie, index) => {

            const card = document.createElement("article");

            card.className = "finder-card";
            card.style.animationDelay = `${index * 60}ms`;

            const poster = document.createElement("div");
            poster.className = "finder-poster";
            poster.textContent = movie.title;

            if (movie.poster) {
                const img = document.createElement("img");

                img.alt = movie.title;

                img.onload = () => {
                    poster.replaceChildren(img);
                };

                img.src = movie.poster;
            }

            const title = document.createElement("h4");

            title.textContent = movie.title;

            const info = document.createElement("p");

            info.textContent =
                (movie.type === "tv" ? "Phim bộ" : "Phim lẻ") +
                " · " + (movie.date.slice(0, 4) || "—") +
                " · ★ " + Number(movie.rating).toFixed(1) + "/10";

            card.append(poster, title, info);

            // Phim có trong MovieLens
            if (movie.movie_id) {

                const button = document.createElement("button");

                button.className = "extra-btn";
                button.textContent = "Gợi ý tương đồng";

                button.onclick = async () => {

                    try {
                        const detail = await getData(
                            "/api/detail/" + movie.movie_id
                        );

                        finderDialog.close();
                        recommend(detail);

                    } catch (error) {
                        alert(error.message);
                    }
                };

                card.appendChild(button);

            } else {

                // Phim ngoài MovieLens hoặc phim bộ
                const link = document.createElement("a");

                link.className = "extra-btn";
                link.textContent = "Xem thông tin";

                link.href =
                    "https://www.themoviedb.org/" +
                    movie.type + "/" + movie.id;

                link.target = "_blank";
                link.rel = "noopener noreferrer";

                card.appendChild(link);
            }

            result.appendChild(card);
        });

    } catch (error) {
        if (version === finderVersion) {
            result.textContent = "Không thể tải danh sách phim.";
        }
    } finally {
        if (version === finderVersion) {
            submit.disabled = false;
        }
    }
};

// Đặt lại lựa chọn
$("finder-reset").onclick = () => {

    finderVersion++;

    finderGenres.clear();
    finderType = "all";

    $("finder-year").value = "0";
    $("finder-results").replaceChildren();
    $("finder-submit").disabled = false;

    document.querySelectorAll("#finder-genres button")
        .forEach(b => b.classList.remove("active"));

    document.querySelectorAll("#finder-types button")
        .forEach(b => {
            b.classList.toggle(
                "active",
                b.dataset.type === "all"
            );
        });
};
// ===== ĐĂNG NHẬP VÀ ĐĂNG KÝ =====

(() => {

    const authDialog = document.getElementById("auth-dialog");
    const authOpen = document.getElementById("auth-open");
    const authMessage = document.getElementById("auth-message");
    const authSubmit = document.getElementById("auth-submit");

    if (!authDialog || !authOpen) return;

    let authMode = "login";
    let currentAccount = null;

    async function authRequest(url, data) {

        const response = await fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(data)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                typeof result.detail === "string"
                ? result.detail
                : "Thông tin tài khoản không hợp lệ"
            );
        }

        return result;
    }

    function setAuthMode(mode) {

        authMode = mode;

        const register = mode === "register";

        document.getElementById("auth-title").textContent =
            register ? "Tạo tài khoản." : "Chào mừng trở lại.";

        document.getElementById("auth-confirm-box").hidden =
            !register;

        document.getElementById("auth-confirm").required =
            register;

        document.getElementById("auth-password").autocomplete =
            register ? "new-password" : "current-password";

        document.getElementById("auth-login-tab")
            .classList.toggle("active", !register);

        document.getElementById("auth-register-tab")
            .classList.toggle("active", register);

        authSubmit.textContent =
            register ? "Đăng ký →" : "Đăng nhập →";

        authMessage.textContent = "";
    }

    document.getElementById("auth-login-tab").onclick =
        () => setAuthMode("login");

    document.getElementById("auth-register-tab").onclick =
        () => setAuthMode("register");

    document.getElementById("auth-close").hidden = true;

    authDialog.addEventListener("cancel", event => {
        event.preventDefault();
});

  async function checkAccount() {

    const response = await fetch("/api/me");

    if (!response.ok) {
        throw new Error("Không kiểm tra được tài khoản");
    }

    const data = await response.json();

    currentAccount = data.logged_in
        ? data.username
        : null;

    if (!currentAccount) {

        authOpen.textContent = "Đăng nhập";

        setAuthMode("login");

        if (!authDialog.open) {
            authDialog.showModal();
        }

    } else {

        authOpen.textContent =
            "👤 " + currentAccount + " · Đăng xuất";
    }
}

    authOpen.onclick = async () => {

        if (currentAccount) {

            if (confirm("Bạn có muốn đăng xuất không?")) {

                try {
                    await authRequest("/api/logout", {});
                    window.location.reload();
                } catch (error) {
                    alert(error.message);
                }
            }

            return;
        }

        setAuthMode("login");
        authDialog.showModal();
    };

    document.getElementById("auth-form").onsubmit =
        async event => {

            event.preventDefault();

            const username =
                document.getElementById("auth-username")
                    .value.trim();

            const password =
                document.getElementById("auth-password").value;

            const confirmPassword =
                document.getElementById("auth-confirm").value;

            if (
                authMode === "register" &&
                password !== confirmPassword
            ) {
                authMessage.textContent =
                    "Mật khẩu xác nhận không khớp.";
                return;
            }

            authSubmit.disabled = true;

            try {

                await authRequest(
                    "/api/" + authMode,
                    { username, password }
                );

                if (authMode === "register") {

                    setAuthMode("login");

                    authMessage.textContent =
                        "Đăng ký thành công! Hãy đăng nhập.";

                    document.getElementById("auth-password")
                        .value = "";

                    document.getElementById("auth-confirm")
                        .value = "";

                } else {

                    window.location.reload();

                }

            } catch (error) {

                authMessage.textContent = error.message;

            } finally {

                authSubmit.disabled = false;

            }
        };

    checkAccount().catch(console.error);

})();
// ===== ĐÁNH GIÁ MÔ HÌNH =====

async function loadEvaluation() {

    const target = $("evaluation-table");

    if (!target) return;

    try {

        const data = await getData("/api/evaluation");

        if (data.status !== "ok") {
            target.textContent = "Chưa có kết quả đánh giá.";
            return;
        }

        const metrics = data.metrics;

        const best = metrics.reduce(
            (a, b) => a.hit_rate > b.hit_rate ? a : b
        );

        const percent = value =>
            (Number(value) * 100).toFixed(2) + "%";

        const stats = $("evaluation-stats");

        stats.replaceChildren();

        const items = [
            ["Người dùng kiểm thử", data.users],
            ["Hit Rate cao nhất", percent(best.hit_rate)],
            ["Top K có Hit Rate cao nhất", best.k]
        ];

        items.forEach(([label, value]) => {

            const box = element("div");

            box.append(
                element("strong", String(value)),
                element("span", label)
            );

            stats.append(box);

        });

        // Bảng kết quả

        const table = element(
            "table", undefined, "matrix-table"
        );

        const header = element("tr");

        ["Top K", "Precision", "Recall", "Hit Rate"]
            .forEach(label => {
                header.append(element("th", label));
            });

        table.append(header);

        metrics.forEach(m => {

            const row = element("tr");

            [
                m.k,
                percent(m.precision),
                percent(m.recall),
                percent(m.hit_rate)
            ].forEach(value => {
                row.append(element("td", String(value)));
            });

            table.append(row);

        });

        target.replaceChildren(table);

        // Biểu đồ

        bars(
            "precision-chart",
            metrics.map(m => ({
                label: "Top " + m.k,
                value: m.precision
            })),
            percent
        );

        bars(
            "recall-chart",
            metrics.map(m => ({
                label: "Top " + m.k,
                value: m.recall
            })),
            percent
        );

        bars(
            "hit-rate-chart",
            metrics.map(m => ({
                label: "Top " + m.k,
                value: m.hit_rate
            })),
            percent
        );

        $("evaluation-protocol").textContent =
            data.protocol;

    } catch (error) {

        target.textContent =
            "Không tải được kết quả: " + error.message;

    }
}

loadEvaluation();
