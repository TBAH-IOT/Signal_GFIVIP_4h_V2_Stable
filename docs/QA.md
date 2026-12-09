# Kiểm chứng bản bàn giao 2.1.1

Ngày kiểm tra local: **09/12/2026**, Windows, Python 3.13. Môi trường cài mới được ghi tại `environment-tested-py313.txt`; numpy/pandas/matplotlib chính được khóa trong `requirements.txt`.

## Đã đạt ở local

- 8 unit tests, gồm phạm vi tài khoản mới từ 01/05, WR trước phí, PNL sau phí, DD từ NAV ngày và các tình huống: SL ban đầu trong nến entry, trailing chỉ dùng nến đã đóng, gap fill theo open, time exit tại mốc 4 giờ và đối chiếu phí của các tình huống này.
- Chạy full replay có vẽ hình bằng môi trường hiện có.
- Cài dependencies vào virtual environment mới và chạy full replay có vẽ hình từ thư mục ngoài repo.
- Cả hai lần đều tái lập 756 lệnh, 591 lệnh thắng trước phí, PNL sau phí +1.396,136259 USDT và Max DD cuối ngày −1,817719%.
- Ledger, NAV cuối ngày và summary của gói cập nhật được kiểm chứng độc lập bằng công thức phí và đối chiếu fill/NAV. Prefix trước cập nhật giữ nguyên 718 lệnh và 218 NAV ngày đã kiểm chứng của tài khoản bắt đầu 01/05; sai số tối đa 1e-8.
- Runner kiểm tra SHA256 40 tệp dữ liệu và cấu hình chiến lược, đối chiếu từng fill/chi phí/NAV, tiền mặt không âm, không chồng coin và replay prefix.
- Nội dung bàn giao đã được kiểm tra để loại đường dẫn tuyệt đối của môi trường phát triển và dấu hiệu credential/token. Không đưa virtual environment, database hoặc phiên đăng nhập vào gói.
- Tệp văn bản chuẩn LF để checksum không thay đổi khi clone trên Windows/Linux.

## CI

Workflow `.github/workflows/verify.yml` chạy kiểm tra checksum, unit tests và full replay trên Python 3.11/3.13. Trạng thái thực tế của từng commit nằm ở tab Actions của repo; nội dung báo cáo local này không thay thế kết quả CI.

## Phạm vi chưa triển khai trong repo

Downloader cập nhật đến ngày mới, engine live/checkpoint/outbox, web và tích hợp tài khoản thực thi là phần developer tiếp tục xây theo `INTEGRATION.md`. Snapshot nghiệm thu từ 01/05/2026 đến 09:30 ngày 09/12/2026 UTC+7. WR trước phí và PNL sau phí tính đến snapshot; Max DD sau phí chỉ dùng NAV của các ngày đã hoàn tất đến 08/12/2026.
