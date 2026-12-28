# builder.js

Cập nhật: 2026-12-24

Các màn của việc dựng vùng, dùng trong `startscreen.js` (file đó giữ luồng + gọi API).

## Bản đồ
- Tiện ích: `el`, `btn`, `nf`, `fmtTime`, `askInline(holder, câu hỏi, nút, onYes, restore)` (hỏi lại ngay tại chỗ, không dùng hộp thoại trình duyệt).
- `drawProgress(box, job, {onCancel, onRetry, onPlay, onBack})` → state. Dòng trạng thái (`msg_vi` / `error_vi` / "Đã dựng xong" / "Đã dừng"), thanh % (mờ khi `waiting`), "x% · đã chạy · còn khoảng" (ẩn ETA khi chờ máy), danh sách bước có thời gian từng bước, bản đồ ô `tileMap` (lưới theo khóa "x_y", màu: Chờ / Đang tải / Đang dựng / Đang kiểm tra / Xong / Lỗi / Dùng chung, chú thích chỉ hiện trạng thái đang có), hộp "Chi tiết" (`logLines` + `logTail`, giữ mở/đóng giữa các lần vẽ). Xong → bảng tóm tắt (Thời gian, Dung lượng, Số ô, Nguồn, Còn thiếu) thay danh sách bước. Nút: Dừng (hỏi "Dừng dựng?"), Vào chơi, Thử lại / Dựng tiếp (sau khi dừng), Quay lại.
- `drawManage(box, data, h)`: thẻ việc hiện tại (Xem), mỗi vùng: tên, "N ô · MB · dựng ngày", nhãn "Dựng dở"/"Có phần cũ", nút Vào, Dựng lại phần cũ / Dựng tiếp (vùng chính hỏi thêm vì mất vài giờ), Xóa (hỏi 1 lần; vùng chính hỏi lần 2 "Đây là vùng chính. Xóa thật?" → "Xóa hẳn"). Nút dựng/xóa khóa khi đang có việc.

## Được dùng bởi
`web/src/startscreen.js`. Kiểu: `web/src/startscreen.css` (mục Builder views).
