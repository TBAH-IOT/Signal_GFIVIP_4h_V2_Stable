# Bàn giao cho developer

## Phạm vi đã có

- Mã factor/onset, ATR, lịch entry và engine backtest khớp lệnh.
- Cấu hình chỉ dành cho V2 ổn định trong `strategy.json`.
- 40 tệp dữ liệu 5m/15m của 20 coin, có checksum; snapshot từ 01/05/2026 đến 09:30 ngày 09/12/2026 UTC+7; Max DD cuối ngày đến 08/12/2026.
- Bộ kết quả chuẩn và hình vốn cuối ngày trong `reference_results/`.
- Đối chiếu độc lập fill/phí/NAV, test tình huống biên, CI và hướng dẫn chạy Windows/macOS/Linux.
- Đặc tả checkpoint, outbox, các event trailing và tiêu chí nghiệm thu live.

## Chạy nghiệm thu

Sau khi clone hoặc giải nén, từ thư mục repo:

    python verify_release.py
    .\Install.ps1
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v
    .\Run.ps1

`results/summary.json` phải khớp `expected_summary.json`; runner tự assert với sai số số thực 1e-8. Danh sách lệnh và vốn ngày phải khớp dữ liệu tham chiếu theo key/timestamp. Cần kiểm tra cả kết quả tổng lẫn ledger, không chỉ WR làm tròn.

## Vị trí đọc code

1. `docs/MODEL_SPEC.md` và `strategy.json`: ý nghĩa tham số và thứ tự xử lý.
2. `run_backtest.features`, `run_backtest.signal_events`: tín hiệu, ATR và entry.
3. `engine.plan`: khớp entry/stop/trailing/time exit trên giá lịch sử.
4. `engine.simulate`: vốn chung, thứ tự sự kiện và chống chồng coin.
5. `valuation.execution_audit`: đối chiếu fill và phí độc lập.
6. `valuation.daily_book`: close ngày UTC+7 và Max Draw Down.
7. `docs/INTEGRATION.md`: phần service live cần triển khai tiếp.

## Cập nhật dữ liệu hoặc chỉnh mô hình

Release này cố định snapshot để tái lập. Muốn kéo đến ngày mới, bên nhận cần xây downloader từ Binance USD-M klines 5m/15m và premiumIndexKlines 15m, kiểm tra continuity, nến đã đóng, listing date và checksum, rồi tạo manifest và kết quả chuẩn mới. Không chỉ sửa ngày cuối trong README hoặc HTML.

Giữ đủ 689 nến warmup trước mốc bắt đầu ở coin đã niêm yết. Open của nến cuối mẫu được dùng khi biết; high/low/close của nến chưa hoàn tất không được dùng để quyết định trailing hoặc phát tín hiệu. Khi đổi snapshot cần audit dữ liệu và replay prefix trước khi cập nhật reference.

Thay tham số, danh mục, phí hoặc cách khớp stop là một phiên bản khác: đổi version/spec hash, chạy lại full replay và nghiệm thu. Code còn giữ các nhánh khớp lệnh tổng quát từ engine đã kiểm chứng; public runner của release khóa cấu hình V2 ổn định để tránh vô tình chạy profile khác.

## Giới hạn cần biết khi triển khai

Backtest OHLC không quan sát được toàn bộ thứ tự tick hoặc thanh khoản. SL gap được xử lý bảo thủ theo open; giá thực thi thực tế còn phụ thuộc sàn và độ trễ. Rổ coin hiện tại gây thiên lệch chọn mẫu theo danh mục còn được theo dõi. Funding, partial fills và phí tính theo điều kiện tài khoản thực tế chưa có trong mô hình này.

Gói không mang theo tài khoản, token, API key hoặc database phiên đăng nhập của môi trường phát triển. Repo GitHub bàn giao được tạo riêng; cấp quyền cho developer trên repo theo tài khoản do chủ repo lựa chọn.

## Prompt giao việc mẫu

> Đọc README, MODEL_SPEC, INTEGRATION và HANDOVER. Chạy bộ replay đóng băng và unit tests trước khi sửa. Sau đó tích hợp V2 ổn định vào stack hiện tại, dùng engine live tuần tự từng nến đã đóng và lưu checkpoint/outbox. Giữ nguyên quy tắc MOM 3%, premium ≤ −0,10%, ATR14 cố định, SL4ATR, kích hoạt1ATR, trailing0,75ATR có hiệu lực nến5m tiếp theo, ngân sách500 và maxhold4h. WR trước phí; PNL sau phí; Max DD từ NAV cuối ngày UTC+7. Không thay các hàm backtest bằng dự báo có dữ liệu tương lai. Hoàn thành kiểm tra parity, restart/idempotency và độ trễ thông báo trước khi nối adapter thực thi.
