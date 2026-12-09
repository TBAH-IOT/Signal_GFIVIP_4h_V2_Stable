# Kiểm chứng bản bàn giao 2.1.0

Ngày kiểm tra local: **09/12/2026**, Windows, Python 3.13. Môi trường cài mới được ghi tại `environment-tested-py313.txt`; numpy/pandas/matplotlib chính được khóa trong `requirements.txt`.

## Đã đạt ở local

- 4 unit tests: SL ban đầu trong nến entry, trailing chỉ dùng nến đã đóng, gap fill theo open, time exit tại mốc 4 giờ và đối chiếu phí của các tình huống này.
- Chạy full replay có vẽ hình bằng môi trường hiện có.
- Cài dependencies vào virtual environment mới và chạy full replay có vẽ hình từ thư mục ngoài repo.
- Cả hai lần đều tái lập 3.108 lệnh, 2.205 lệnh thắng trước phí, PNL sau phí +1.485,083776 USDT và Max DD cuối ngày −11,574866%.
- Toàn bộ ledger 3.108 hàng, NAV cuối ngày 1.069 hàng, đóng góp 3 năm và summary khớp reference với sai số tối đa 1e-8.
- Runner kiểm tra SHA256 40 tệp dữ liệu và cấu hình chiến lược, đối chiếu từng fill/chi phí/NAV, tiền mặt không âm, không chồng coin và replay prefix.
- Nội dung bàn giao đã được kiểm tra để loại đường dẫn tuyệt đối của môi trường phát triển và dấu hiệu credential/token. Không đưa virtual environment, database hoặc phiên đăng nhập vào gói.
- Tệp văn bản chuẩn LF để checksum không thay đổi khi clone trên Windows/Linux.

## CI

Workflow `.github/workflows/verify.yml` chạy kiểm tra checksum, unit tests và full replay trên Python 3.11/3.13. Trạng thái thực tế của từng commit nằm ở tab Actions của repo; nội dung báo cáo local này không thay thế kết quả CI.

## Phạm vi chưa triển khai trong repo

Downloader cập nhật đến ngày mới, engine live/checkpoint/outbox, web và tích hợp tài khoản thực thi là phần developer tiếp tục xây theo `INTEGRATION.md`. Snapshot dùng để nghiệm thu kết thúc ngày 04/12/2026 UTC+7.
