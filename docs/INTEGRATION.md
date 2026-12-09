# Tích hợp engine live và thông báo

Tài liệu này là hợp đồng triển khai cho developer. Code đi kèm chạy backtest offline; các ví dụ event và checkpoint dưới đây là đặc tả cho service live cần xây tiếp, không phải endpoint đã có trong repo.

## Luồng dữ liệu

    Binance public price + premium 15m đã đóng
        -> tính factor/onset và ATR
        -> entry tham chiếu tại open 15m tiếp theo
        -> quản lý SL trên nến 5m đã đóng
        -> ghi ledger + checkpoint + event trong một transaction
        -> web cập nhật trạng thái; dịch vụ gửi thông báo đọc event

Không gọi `engine.plan()` trên một đường giá có nến tương lai rồi dùng kết quả làm tín hiệu live. Hàm đó lập kế hoạch thoát cho backtest. Engine live cần đi tuần tự từng mốc theo thứ tự trong MODEL_SPEC.

## Trạng thái cần lưu bền vững

Mỗi vị thế lưu: model/version/spec hash, trade ID, coin, signal close timestamp, entry timestamp/price, ngân sách, notional, quantity, tỷ lệ ATR `a`, deadline 4h, H của nến 5m đã hoàn tất, SL đang có hiệu lực, SL chờ áp dụng, thời điểm SL mới có hiệu lực, trạng thái trailing, nến 5m cuối đã xử lý và phí đã ghi nhận.

Ở cấp portfolio lưu tiền mặt/tiền giữ chỗ, vị thế còn mở, cursor nến của từng coin, trạng thái active trước đó và event cursor. Tạo ID ổn định từ model/spec + coin + entry timestamp; đặt unique key để retry không nhân đôi lệnh hoặc thông báo. Xử lý 20 coin trong cùng lịch sự kiện với thứ tự ưu tiên cố định, thoát trước entry cùng timestamp.

## Ba nhóm thông báo

| Event đề xuất | Khi phát | Nội dung |
| --- | --- | --- |
| `trade.opened` | Entry được ghi nhận | Entry, ngân sách, initial SL, mức kích hoạt, deadline |
| `trailing.activated` | Lần đầu đạt điều kiện trên high nến đã đóng | H, SL kế tiếp, thời điểm có hiệu lực |
| `trade.closed` | Ghi nhận fill thoát | Giá, thời điểm, lý do STOP/TRAILING/TIME, PNL sau phí |

Mọi lần nâng SL tiếp theo phát `stop.updated` cho dashboard/SSE. Có thể gửi push mỗi lần khi người dùng bật tùy chọn đó; mặc định tránh gửi hàng loạt thông báo cùng nội dung. Dù không push, web vẫn cần hiện mức SL và thời điểm có hiệu lực. Không được lược bỏ cập nhật SL trong engine để giảm số thông báo.

Payload đề xuất cho `stop.updated`:

    {
      "event_id": "durable-unique-id",
      "trade_id": "stable-id",
      "type": "stop.updated",
      "coin": "EXAMPLE",
      "closed_5m_ms": 0,
      "known_at_ms": 0,
      "effective_from_ms": 0,
      "previous_stop": 96.0,
      "next_stop": 101.235,
      "completed_high": 102.0,
      "model_version": "2.1.0"
    }

Timestamp 0 trong ví dụ là placeholder; production dùng milliseconds UTC thật. Tách thời điểm thị trường, lúc hệ thống biết dữ liệu và lúc gửi tới người dùng để đo độ trễ. Hiển thị UTC+7 trên giao diện.

## Khôi phục và dữ liệu thiếu

Chỉ một writer quản lý portfolio. Transaction phải commit ledger, trạng thái và outbox event cùng lúc; gửi thông báo từ outbox với idempotency key. Khi reconnect, client lấy snapshot rồi tiếp tục từ event cursor.

Khi restart, nạp checkpoint và chạy bù theo đúng thứ tự nến. Nến đã xử lý không được làm thay đổi H/SL lần nữa hoặc tạo entry trùng. Đánh dấu lệnh/tín hiệu backfill; không gửi lịch sử như cảnh báo live mới. Nếu mất nến hoặc premium, báo trạng thái stale và tải lại; không nội suy để tạo onset.

Nếu restart đúng boundary 5m, xử lý fill theo SL cũ trước khi áp dụng cập nhật phát sinh ở cuối nến vừa đóng. Kết quả tại từng prefix phải khớp kết quả backtest bị cắt ở đúng mốc đó.

## Tách mô phỏng và thực thi

Website theo dõi mô phỏng chỉ tính và hiển thị SL. Để tự sửa stop trên tài khoản người dùng cần thêm broker/exchange adapter, nhận trạng thái fill thật và đối chiếu sổ lệnh. Khi tích hợp, giữ riêng simulated entry/exit với actual fill; không dùng kết quả backtest làm xác nhận đã khớp lệnh.

PNL hiện tại của lệnh mở dựa trên quote mới nhất và chi phí mô hình; lệnh đã đóng dùng realized net PNL. Nếu quote cũ, hiển thị stale thay vì coi đó là realtime. Khi đủ 4h nhưng chưa xác nhận được giá/fill thoát, giữ trạng thái pending settlement và chưa đưa vào WR.

## Nghiệm thu tích hợp

1. Replay chính snapshot đính kèm phải khớp `expected_summary.json`, ledger và NAV ngày tham chiếu.
2. Trên một entry P=100, a=1%, high đầu tiên=102: SL mới 101,235 chỉ áp dụng từ nến kế tiếp.
3. Gap xuống dưới SL phải dùng giá fill thực tế; không khẳng định đã thoát ở SL.
4. Restart trước/sau kích hoạt trailing cho cùng trạng thái và cùng event ID.
5. Không xử lý trùng nến, không chồng lệnh cùng coin, không mở vượt tiền mặt.
6. Max DD dùng close cuối ngày UTC+7; WR trước phí, PNL sau phí.
7. Thử live bằng dữ liệu và fill mô phỏng trước khi nối tài khoản thực thi.
