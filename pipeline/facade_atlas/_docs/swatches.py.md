# swatches.py

Cập nhật: 2026-12-19

**Mục đích**: danh sách mảnh "da" vật liệu cho atlas v2: `SW = [{id, kind, cell, rect, m, neutral?, smooth?, flat?, gain?}]` (rect = phần trăm của ô đã nắn `data/work/facade_atlas/cells/<cell>.png`, m = mét phủ bởi cả mảnh).

## Liên quan
pack_atlas.py (đọc, cắt, khử sáng, đóng atlas) - qua: id/kind -> meta.json["swatches"]; pipeline/winunit.py (dùng theo id).

## Được dùng bởi
pack_atlas.py
