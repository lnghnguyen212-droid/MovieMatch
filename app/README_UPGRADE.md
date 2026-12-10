# MovieMatch nâng cấp
1. Dừng Uvicorn (Ctrl+C), sao lưu thư mục app hiện tại.
2. Giải nén ZIP vào C:\MovieMatch, ghi đè các file trùng. Giữ nguyên .env, .venv và data hiện có. Không chạy lại load_to_postgres.py.
3. python -m pip install -r requirements.txt
4. python scripts/evaluate_model.py (tính riêng chỉ số từ ratings.csv, không ghi đè mô hình đang phục vụ).
5. python -m uvicorn app.main:app --reload
6. Ctrl+F5 trên trình duyệt.
Thư viện cá nhân lưu PostgreSQL theo cookie ngẫu nhiên của trình duyệt; chưa có đăng nhập, không đồng bộ qua thiết bị; quyền CREATE TABLE cần có. Bảng movie_profiles tự tạo khi dùng thư viện.
Cá nhân hóa dùng tổng điểm tương đồng nhân (rating-3), loại phim đã đánh giá, chỉ dùng các cạnh Top 20 đã lưu. Đánh giá offline kiểm tra biến thể này, không sử dụng bảng similarity production.
Khi triển khai Render, đặt DATABASE_URL, TMDB_API_KEY trong Environment, thêm data/ml-latest-small/links.csv và ratings.csv cùng data/evaluation.json vào bản deploy nếu giấy phép dữ liệu cho phép (hoặc cung cấp qua nguồn riêng). Không commit .env. Thêm logo TMDB được duyệt theo https://developer.themoviedb.org/docs/faq với thông báo đã có trong footer.
