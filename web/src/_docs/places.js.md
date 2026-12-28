# places.js (D32, 2026-12-28)

Tên địa điểm gần chim. Chỉ dữ liệu + khoảng cách, không đụng DOM.

## Việc
- `load(regionId)`: đọc `assets/places/<vùng>/places.json`, không có thì `assets/places/places.json` (chỉ nhận khi trường `region` khớp). Không có file = không có địa điểm, không báo lỗi. Chỉ giữ địa điểm có ảnh và toạ độ hợp lệ.
- `update(x, z)`: gọi mỗi khung từ `main.js` tick; tính khoảng cách mỗi 6 khung (`CHECK`). Chỉ địa điểm gần nhất trong bán kính (`radius` = bbox + 40 m, do script ảnh ghi).
- Chống nhấp nháy: địa điểm hiện tại giữ tới khi chim ra xa 1,15 × bán kính (`LEAVE`); địa điểm khác chỉ thắng khi gần hơn 20 m (`SWITCH`).
- `onChange(place|null)` → `main.js` gọi `gallery.setNear`. `reset()` khi tạm dừng.
- `photoUrl(place, photo)`: đường dẫn ảnh tương đối `assets/places/...`.

## Bản đồ
`Places` · `load` · `photoUrl` · `update` · `reset`.

## Được dùng bởi
`src/main.js` (tạo, `load`, `update` trong tick, `reset` khi `pause()`), `src/gallery.js` (`photoUrl`).

## Liên kết
Dữ liệu: `pipeline/places/fetch_place_photos.py` → `web/assets/places/places.json`. Hợp đồng: `{region, places:[{id,name,position:{x,z},radius,photos:[{file,kind,author,licence,licenceUrl,sourceUrl,title,date,cam}]}]}`; x = đông, z = −bắc (toạ độ cảnh, như `landmarks.glb`).
