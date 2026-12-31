# check_lm_overlap.py

Kiểm: không còn nhà tile nào giao với footprint / building:part / `lot` của công trình trong inventory (sau các lệnh bỏ của zone.py: id `osm` + `landmarks.cut`). In bảng, exit 1 nếu có.

## Chạy
`python pipeline/check_lm_overlap.py [--src prep|osm] [--margin 0] [--min-overlap 1.5]`
- `--src osm` ngay sau `inventory.py` (đúng cái bản dựng sau sẽ thấy, chậm ~2-3 phút); `--src prep` (mặc định) sau khi dựng.
- 2026-12-29: cả hai nguồn OK (72 công trình, 103 id bỏ).

## Liên kết
- Đọc `data/raw/landmarks/<vùng>/{inventory,footprints}.json` (`landmarks/inventory.py`), `data/work/<vùng>/tiles/*/prep.pkl`.

Cập nhật: 2026-12-29
