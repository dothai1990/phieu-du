# pipeline/places: ảnh thật cho từng địa điểm

Lấy ảnh Wikimedia Commons cho các nơi trong game, ghi `web/assets/places/places.json`.

| File | Việc |
|---|---|
| `fetch_place_photos.py` | chọn + tải ảnh, ghi places.json (`_docs/fetch_place_photos.py.md`) |

## Liên kết
- Vào: `data/raw/landmarks/<vùng>/places_list.json`. Đọc bởi `web/src/places.js`, `gallery.js`. Ảnh thêm tay: `data/work/lm_1230/add_hilton.py`.

Cập nhật: 2026-12-30
