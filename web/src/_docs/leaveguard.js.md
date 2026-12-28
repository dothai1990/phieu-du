# leaveguard.js (D32, 2026-12-28)

Chống lỡ tay Ctrl+W đóng tab giữa chuyến bay.

## Việc
- `beforeunload` (khi `playing()` = trạng thái `play` hoặc `pause`, không phải menu): trình duyệt hỏi "Rời trang?". Chrome chỉ hỏi khi người chơi đã bấm/gõ trong trang.
- Toàn màn hình: `navigator.keyboard.lock(['KeyW'])` (Chromium) để Ctrl+W tới trang; listener capture nuốt Ctrl+W (không đóng, không làm chim bay). Thoát toàn màn hình thì `unlock()`. Không có API thì bỏ qua. Chỉ khoá KeyW: Esc vẫn như cũ (không phải giữ Esc).
- `toggleFullscreen()`: phím F (chưa có nút toàn màn hình trước đó; F không trùng phím nào).

## Bản đồ
`LeaveGuard` · `toggleFullscreen` · `_sync` (fullscreenchange).

## Được dùng bởi
`src/main.js` (`new LeaveGuard({playing})`, KeyF).

## Giới hạn
Ngoài toàn màn hình, trình duyệt không cho trang chặn Ctrl+W; chỉ có hộp hỏi `beforeunload`.
