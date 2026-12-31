# flybot_kinds.mjs (tools)

Cập nhật: 2026-12-31

Xếp lại loại lỗi của bot bay kiểm, dùng chung hai phía: `flybot_page.js` (lúc phát hiện, trước khi gộp trong ô) và `flybot.mjs` `report()` (để `--report` xếp lại được kết quả cũ, không phải bay lại).

## Hàm
- `noCollider(mesh)`: tên có `_NoCol` (chi tiết mặt tiền, đồ lặt vặt — không va chạm theo thiết kế).
- `classify(issue)` (sửa tại chỗ, gọi lặp không đổi):

| điều kiện | loại mới | độ nặng |
|---|---|---|
| `pass-through` / `roof-fall-through` trên mesh `_NoCol` | `no-collider-by-design` | 10 |
| `object-in-road` trên `Bldg_*` (bề rộng đường lấn chân nhà) | `road-under-building` | × 0,5 |
| `object-in-road` trên `Near_*` / `Detail_*` (bộ phận của nhà đó) | `facade-in-road` | × 0,4 |

`object-in-road` còn lại = vật khác hẳn (công trình riêng, vật lạ) trên lòng đường. Lưu ý: `Near_*` gộp cả `Clut_` nên trong `facade-in-road` vẫn có thể có đồ đặt ra đường.

## Được dùng bởi
`flybot_page.js` (`mkIssue`, `push`), `flybot.mjs` (`report`).
