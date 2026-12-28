# input.js

Cập nhật: 2026-12-19

Bàn phím, chuột (khóa con trỏ; không khóa được thì kéo chuột để xoay hướng), giữ chuột trái = nhìn quanh (D26), cuộn chuột.

## Bản đồ
- Input: keys, `lookHeld`, consume() -> {dx, dy, wheel, look}, lock(retry), onKeyPress, onLockLost
- mousedown trên canvas khi đang chơi mà chưa khóa (vd sau Esc) -> `lock()` lại, và cú bấm đó KHÔNG tính là giữ chuột trái; nếu Chrome từ chối thì thử lại 1 lần sau 1,1 s, không báo lỗi
- mousedown nút trái khi đã khóa -> `lookHeld = true`; mouseup nút trái, mất khóa con trỏ hoặc blur cửa sổ -> `lookHeld = false`
- `look` trong consume() chỉ đúng khi `lookHeld && enabled`; selftest bơm `input.dx`/`input.lookHeld` trực tiếp
- chuột phải: chặn menu ngữ cảnh trên canvas khi đang chơi

## Liên quan
- (DOM); main.js (`onLockLost` -> pause)

## Được dùng bởi
- main.js, player.js, selftest.js
