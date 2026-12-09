# Đặc tả V2 ổn định

## Phạm vi tài khoản

Backtest chỉ từ **01/05/2026 00:00 UTC** đến thời điểm snapshot hiện tại ghi trong manifest. Khởi tạo vốn mới 10.000 USDT tại mốc đó. 689 nến 15 phút trước mốc chỉ để tính factor/ATR/onset; không carry vị thế hoặc PNL. WR và PNL gồm lệnh đã đóng đến snapshot; DD chỉ từ NAV sau phí cuối các ngày UTC+7 đã hoàn tất.

## Quy tắc tín hiệu

Tất cả timestamp nội bộ là milliseconds UTC. Danh mục, thứ tự ưu tiên và SHA256 dữ liệu nằm trong `manifest.json`. Khung tính factor là **15 phút**; chân trời của MOM và thời gian giữ là **4 giờ**. ATR trailing được xử lý trên **5 phút**.

Với close của nến 15 phút đã hoàn tất là C[t]:

    MOM[t] = C[t] / C[t-16] - 1
    q03[t] = rolling_quantile(MOM, window=672, min_periods=168, q=0.03)
    q99[t] = rolling_quantile(MOM, window=672, min_periods=168, q=0.99)
    active[t] = MOM[t] <= q03[t] AND q99[t] > q03[t] AND BASIS[t] <= -0.001
    onset[t] = active[t] AND NOT active[t-1]

Pandas quantile mặc định dùng nội suy tuyến tính. Các giá trị MOM/BASIS phải có dữ liệu. Quantile bao gồm chính nến vừa đóng, không bao gồm nến còn chạy. `q99 > q03` là điều kiện loại cửa sổ suy biến. BASIS trong gói là **close của Binance USD-M premiumIndexKlines**, không phải funding rate.

Một onset được xét vào tại open nến 15 phút kế tiếp. Onset xuất hiện khi coin đang có vị thế được bỏ qua, không xếp hàng để vào sau khi thoát. Vốn chung bắt đầu 10.000 USDT; mỗi vị thế giữ ngân sách 500 USDT. Thoát và giải phóng vốn trước khi xét entry cùng mốc thời gian; entry đồng thời theo thứ tự coin trong manifest. Không chồng vị thế cùng coin, không vay vốn.

## ATR cố định lúc vào

    TR[t] = max(high-low, abs(high-previous_close), abs(low-previous_close))
    ATR14[t] = EWM(TR, alpha=1/14, adjust=False, min_periods=14)
    a = ATR14[t] / C[t]

`a` là tỷ lệ, ví dụ 0,01 nghĩa là 1%. Dùng ATR của nến tín hiệu đã đóng và cố định `a` đến lúc thoát. Đây là EWM theo Pandas; cần khớp cả cách khởi tạo khi port sang ngôn ngữ khác.

## Quản lý vị thế LONG

Gọi giá vào là P. Không DCA, không chốt từng phần và không có TP cố định.

    initial_SL = P * (1 - 4*a)
    activation_price = P * (1 + a)
    H = max(P, high của mọi nến 5 phút đã hoàn tất từ lúc vào)
    trailing_candidate = H * (1 - 0.75*a)
    next_SL = max(initial_SL, trailing_candidate) khi H >= activation_price

SL ban đầu có hiệu lực ngay sau entry. Trong một nến 5 phút, chỉ sử dụng SL đã biết tại lúc bắt đầu nến đó. Sau khi xử lý nến hoàn tất mới cập nhật H và SL cho nến tiếp theo. Không dùng high vừa xuất hiện để giả định đã đặt SL mới trước low trong cùng nến.

Thứ tự xử lý của engine:

1. Tại mốc hết 4 giờ, ưu tiên time exit ở open hợp lệ.
2. Trước hạn, nếu open đã ở dưới/đúng SL đang có hiệu lực, thoát ở open (gap fill).
3. Nếu low chạm SL, thoát ở SL; timestamp ghi sổ tại boundary kết thúc nến 5 phút đó.
4. Nếu chưa thoát, cập nhật đỉnh H sau khi nến đóng, áp dụng SL mới từ nến kế tiếp.

Engine chỉ khớp qua nến có `count > 0`, ngoại trừ open cuối cùng được biết tại mốc snapshot. Không tự tạo giao dịch trong khoảng không có nến hợp lệ. `exit_ms` là mốc ghi nhận trong lưới 5 phút; `effective_exit_ms = exit_ms - 1` cho fill intrabar để phân bổ đúng ngày, còn fill tại open dùng nguyên timestamp.

## Ví dụ trailing

P = 100 và a = 1%:

- SL ban đầu = 96; ngưỡng bật trailing = 101.
- Nến 5 phút đầu hoàn tất có high = 102: SL cho nến kế tiếp = max(96, 102 × 0,9925) = 101,235.
- Low của nến đầu không được kiểm tra bằng SL 101,235 vừa tính cuối nến.
- Nếu nến kế tiếp mở ở 100, mô phỏng thoát ở 100, thay vì 101,235.

## Phí và PNL

    budget = 500
    fee_one_side = 0.0005
    entry_notional = budget / (1 + fee_one_side)
    quantity = entry_notional / entry_price
    gross_PNL = quantity * (exit_price - entry_price)
    modeled_cost = entry_notional * 0.001
    net_PNL = gross_PNL - modeled_cost

Chi phí mô hình hai đầu được tính trên **notional lúc vào**, đã bao gồm phần slippage mô phỏng. Không cộng thêm phí lần nữa. Funding chưa được tính. Đơn vị vị thế không dùng đòn bẩy để tăng notional vượt 500 USDT ngân sách.

## Chỉ tiêu

- **WR trước phí** = số lệnh đã đóng có gross PNL > 0 / tổng số lệnh đã đóng. Gross PNL = 0 nằm trong mẫu số và không tính là thắng. Lệnh hòa vốn sau phí vẫn là thắng trước phí nếu gross PNL > 0.
- **PNL sau phí (%)** = tổng net PNL của lệnh đã đóng / 10.000 × 100. Không tính % trên ngân sách 500 cho chỉ tiêu tổng danh mục.
- **NAV cuối ngày** = tiền mặt + số lượng còn giữ × close của nến 23:55–24:00 UTC+7, gồm phí đã ghi nhận. Phí thoát được ghi nhận khi thực sự đóng vị thế trong mô phỏng.
- **Max Draw Down cuối ngày (%)** = min(NAV ngày / đỉnh NAV cuối ngày trước đó, kể cả vốn ban đầu, − 1) × 100. Không lấy đáy tạm thời giữa ngày.
- Chỉ báo cáo ngày UTC+7 đã hoàn tất. Đóng góp theo năm là thay đổi NAV cuối năm chia 10.000, không reset tài khoản mỗi năm.

`valuation.py` đối chiếu độc lập từng fill, vốn và chi phí trước khi xuất số liệu. Đổi mô hình phí, danh mục, ATR, cách khớp stop hoặc mốc thời gian cần tạo bộ kết quả chuẩn mới.
