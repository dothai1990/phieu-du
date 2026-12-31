# gallery.js (D32, 2026-12-28)

Thông báo tên nơi + bộ ảnh thật. DOM tự dựng trong constructor (không sửa `index.html` cho phần này); kiểu ở `src/places.css`.

## Việc
- Thông báo nhỏ giữa trên cùng: tên nơi + "Xem ảnh (P)"; bấm vào cũng mở (cảm ứng).
- `show()` mở bộ ảnh (phím P hoặc bấm): ảnh chỉ tải khi mở, ảnh kế tải trước 1 tấm. `close()` đóng (Esc, P, nút "Đóng", bấm nền).
- Trái/phải: nút ‹ ›, phím mũi tên hoặc A/D, vuốt ngang > 50 px. Đếm "3/8" (ẩn khi chỉ 1 ảnh). Ghi công nhỏ dưới đáy: "Ảnh: <tác giả> · <giấy phép>", bấm mở trang Commons.
- Khi mở: listener `keydown` pha capture nuốt mọi phím (không còn điều khiển bay); `main.js` bỏ `player.update`, thả khoá chuột (`onOpen`), đóng thì khoá lại (`onClose`). Esc khi chuột đang khoá bị trình duyệt nuốt: vì thế mở là thả khoá trước, và `input.onLockLost` bỏ qua `pause()` lúc `gallery.open`.

## Bản đồ
`Gallery` · `_build` · `setNear(place|null)` · `show` · `close` · `go(±1)` · `_render` · `_key`.

## Được dùng bởi
`src/main.js` (`gallery.show()` ở `onKeyPress` KeyP, `setNear` qua `places.onChange`, `open` chặn bay, `onOpen`/`onClose`).

## Lưu ý
Chữ giao diện theo skill `tu-ngu-giao-dien`: "Xem ảnh", "Đóng", "Ảnh: ... · CC BY-SA 4.0". Phím trong bảng "Phím" (`index.html`): P Xem ảnh, F Toàn màn hình.

## 2026-12-29 sửa phím (review_1229 mục UI)
- `_key` bỏ qua `e.repeat` (giữ P > 0,5 s không còn mở rồi đóng ngay); không nuốt phím trình duyệt: có Ctrl/Meta/Alt hoặc `F1..F12` thì thoát sớm (F5, F12, Ctrl+R chạy bình thường).
- `_escLock(on)`: khi toàn màn hình (Chromium) mở bộ ảnh thì `navigator.keyboard.lock(['KeyW','Escape'])`, đóng thì `lock(['KeyW'])` (leaveguard giữ KeyW). Nhấn Esc ngắn chỉ đóng bộ ảnh, không thoát toàn màn hình (giữ ~2 s vẫn thoát). `?galesc=0` = cũ (nuốt mọi phím, không khoá Esc).
