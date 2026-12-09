# Signal GFIVIP 4h — V2 ổn định

Mã chiến lược LONG và backtest độc lập cho **MOM quantile 3% + BASIS ≤ −0,10% + ATR trailing**. Gói bàn giao cho developer gồm dữ liệu đóng băng, bộ kiểm chứng, biểu đồ vốn và tài liệu tích hợp thông báo. Chạy offline, không cần API key.

**Bản bàn giao:** 2.1.1 · đóng gói ngày 09/12/2026. **Kỳ backtest:** tài khoản mới từ 01/05/2026 00:00 UTC (07:00 UTC+7) đến **09:30 ngày 09/12/2026, UTC+7**. WR và PNL lấy các lệnh đã đóng đến mốc này; Max DD dùng vốn cuối ngày, chốt đến hết **08/12/2026**. 689 nến trước ngày bắt đầu chỉ để warmup factor, không mang vị thế hoặc PNL vào tài khoản mới.

## Chạy nhanh

Cần Python 3.11–3.13. Trên Windows, mở PowerShell tại thư mục repo:

    .\Install.ps1
    .\Run.ps1

Trên macOS/Linux:

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python run_backtest.py

Chỉ in bảng thông số, bỏ qua vẽ hình:

    .\.venv\Scripts\python.exe run_backtest.py --no-plot

Chỉ định thư mục kết quả:

    .\.venv\Scripts\python.exe run_backtest.py --output results/replay

Kết quả tạo tại `results/`: bảng thông số, summary JSON/CSV, danh sách lệnh, vốn cuối ngày, đóng góp theo năm và biểu đồ PNG/SVG. `reference_results/` giữ kết quả đã kiểm chứng để đối chiếu.

## Kết quả chuẩn từ 01/05/2026 đến snapshot hiện tại

Vốn ban đầu **10.000 USDT**, ngân sách **500 USDT/lệnh**, đủ 20 coin.

| Chỉ tiêu | Giá trị |
| --- | ---: |
| Lệnh đã đóng | 756 |
| Lệnh thắng trước phí | 591 |
| Winrate trước phí | 78,17% |
| PNL sau phí | +13,96% |
| PNL sau phí, USDT | +1.396,14 |
| Max Draw Down cuối ngày sau phí | −1,82% |
| Vốn cuối ngày cuối cùng | 11.396,14 USDT |
| Đỉnh → đáy của Max DD | 29/10/2026 → 05/11/2026 |

![Đường vốn và Max Draw Down cuối ngày](reference_results/v2_stable_eod.png)

Đây là kết quả backtest của snapshot nêu trên. Rổ cố định gồm 20 coin có đủ dữ liệu trong kỳ backtest. Tổng chi phí hai chiều 0,10% trên notional lúc vào, bao gồm phần slippage mô phỏng; funding chưa được đưa vào. Stop được mô phỏng theo OHLC, chưa mô phỏng độ sâu sổ lệnh hoặc độ trễ thực thi của người dùng.

## Logic chính

1. Tính MOM16 trên nến 15 phút đã đóng, tương đương biến động giá 4 giờ. Điều kiện vào: MOM không cao hơn quantile 3% trong cửa sổ 672 quan sát, tối thiểu 168; premium-index close ≤ −0,001. Phát sự kiện khi điều kiện chuyển từ sai sang đúng.
2. LONG tại open nến 15 phút kế tiếp. Mỗi coin tối đa một vị thế; các coin dùng chung vốn và không vay thêm để mở lệnh.
3. ATR14 từ True Range của nến 15 phút đã đóng, EWM alpha = 1/14, chia cho close nến tín hiệu. Tỷ lệ ATR được cố định lúc vào.
4. SL ban đầu cách entry 4 ATR. Khi đỉnh giá của các nến 5 phút đã hoàn tất đạt +1 ATR, bật trailing cách đỉnh 0,75 ATR. Mức SL mới có hiệu lực từ nến 5 phút tiếp theo.
5. Đóng vị thế còn mở sau đúng 4 giờ. Gap qua SL được khớp theo open thực tế của nến, không giả định luôn thoát đúng giá SL.

Quy tắc và cách tính phí đầy đủ: [MODEL_SPEC.md](docs/MODEL_SPEC.md). Checklist bàn giao: [HANDOVER.md](docs/HANDOVER.md). Tích hợp tín hiệu, checkpoint và thông báo: [INTEGRATION.md](docs/INTEGRATION.md).

## Tệp quan trọng

| Tệp | Vai trò |
| --- | --- |
| `run_backtest.py` | Factor, ATR, lập lịch tín hiệu, in bảng, vẽ hình |
| `engine.py` | Khớp lệnh, trailing, giữ vốn, lịch thoát và PNL |
| `valuation.py` | Đối chiếu từng fill, phí, NAV và vốn cuối ngày UTC+7 |
| `strategy.json` | Cấu hình V2 ổn định đã khóa |
| `manifest.json` | Danh mục và SHA256 của 40 tệp dữ liệu giá/premium |
| `expected_summary.json` | Kết quả chuẩn mà replay phải khớp |
| `tests/` | Các tình huống biên về SL, trailing, gap và phí |
| `verify_release.py` | Kiểm tra tính đầy đủ và checksum gói bàn giao |

Kiểm tra gói và quy tắc thực thi:

    python verify_release.py
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v

Backtest còn tự đối chiếu checksum dữ liệu, từng fill/phí/NAV, giới hạn vốn, chồng vị thế và kết quả tại mốc cắt sớm để kiểm tra việc dùng dữ liệu tương lai. Thay cấu hình cần tạo phiên bản và bộ kết quả chuẩn mới.

## Phạm vi bàn giao

Repo cung cấp mã chiến lược, backtest và đặc tả tích hợp. Backend live, database checkpoint, web, gửi Telegram/email và kết nối tài khoản giao dịch là các phần bên nhận triển khai theo tài liệu tích hợp. Các hàm lập kế hoạch trong `engine.py` phục vụ backtest và đọc đường giá lịch sử; developer cần dùng quy trình xử lý từng nến đã đóng trong tài liệu khi xây engine live.
