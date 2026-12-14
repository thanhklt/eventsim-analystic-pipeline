# ClickHouse local

Chạy từ thư mục gốc dự án. Trên máy hiện tại, infra/.env đã được tạo và Git bỏ qua. Trên máy mới, chỉ tạo tệp này khi chưa có volume dữ liệu:

```powershell
python -c "import secrets; f=open('infra/.env','x'); f.writelines('CH_'+k+'_PASSWORD='+secrets.token_hex(24)+'\n' for k in ['ADMIN','READER','WRITER']); f.close()"
```

Khởi động và mở SQL console:

```powershell
docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --wait --no-deps clickhouse
docker compose -f infra/docker-compose.yml exec clickhouse clickhouse-client --user streamify_admin --database streamify
```

HTTP trên máy host dùng 127.0.0.1:8123, native dùng 127.0.0.1:9000. Container cùng mạng eventsim-net dùng clickhouse:8123.

| User | Khóa trong infra/.env | Quyền |
|---|---|---|
| streamify_admin | CH_ADMIN_PASSWORD | Quản trị |
| spark_writer | CH_WRITER_PASSWORD | SELECT, INSERT, CREATE TABLE trong streamify |
| streamlit_reader | CH_READER_PASSWORD | SELECT trong streamify |

Giữ lại infra/.env và volume clickhouse-data. Thay đổi tệp môi trường không tự đổi mật khẩu của hai tài khoản được tạo bằng SQL. Dừng riêng dịch vụ bằng `docker compose -f infra/docker-compose.yml stop clickhouse`.
