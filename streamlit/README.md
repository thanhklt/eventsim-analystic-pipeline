# Streamify

Chạy từ thư mục streamlit trên Windows với Python 3.11 trở lên. Nếu đã có môi trường .venv và thư viện, chỉ cần chạy lệnh cuối.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Mở http://localhost:8501. Khi chưa có clickhouse.toml, ứng dụng dùng demo.json.gz gồm hai giờ listen ngày 11/12/2026 UTC, chỉ chứa bảy trường phục vụ phân tích.

## Kết nối ClickHouse

1. Sao chép cấu hình bằng `Copy-Item clickhouse.example.toml clickhouse.toml`. Tệp thật đã được bỏ qua trong Git.
2. Điền host (không có giao thức), port HTTP (thường 8123) hoặc HTTPS (thường 8443, secure = true), database, table và tài khoản chỉ đọc. Nếu chạy trong container, host là tên dịch vụ trên mạng Docker.
3. Giữ model = "three_minute" và điền mật khẩu CH_READER_PASSWORD của streamlit_reader. Spark tự đọc CH_WRITER_PASSWORD từ infra/.env nếu biến môi trường chưa đặt.

Từ root repo, chạy với Spark 4.2.0 và Scala 2.13 khi Kafka và ClickHouse đã sẵn sàng.

```powershell
spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.13:4.2.0 kafka_to_clickhouse.py
```

Spark tạo ba bảng từ data_model.sql. Dashboard đọc agg_song_minute cho bài hát và gói, agg_geo_song_minute cho khu vực, agg_audience_minute cho người nghe (uniqExactArray). Luôn đọc FINAL. Ba lần ghi độc lập nên trong lúc cập nhật, số liệu có thể lệch nhau tạm thời. Giữ checkpoint cùng các bảng khi khởi động lại.

Khi mở trang, ứng dụng truy vấn lại mỗi 15 giây (refresh_seconds, tối thiểu 5). latest lấy đến hết phút chứa sự kiện mới nhất để xem cả dữ liệu lịch sử. Phút cuối có thể chưa đủ dữ liệu. now dùng các phút đã hoàn thành theo đồng hồ UTC. Nếu lỗi, ứng dụng thông báo và thử lại, không thay bằng dữ liệu mẫu.

Ứng dụng đọc hai cửa sổ liên tiếp 5, 15 hoặc 60 phút. Tỷ lệ tăng so với cửa sổ trước. Mục tăng mạnh chỉ tính bài có ít nhất 3 lượt ở kỳ trước. Người nghe được đếm riêng theo userId, bài hát theo cặp tên bài và nghệ sĩ. Mỗi lần làm mới tải tối đa 120 phút bản ghi về Python. Với lưu lượng lớn nên tổng hợp trước trong ClickHouse.
