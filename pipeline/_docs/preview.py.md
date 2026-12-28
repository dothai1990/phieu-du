# preview.py

Cập nhật: 2026-12-19

**Mục đích**: Dựng ảnh kiểm tra bằng Eevee từ `city.glb` + `landmarks.glb` + cây → `data/preview/`. Vòng 2: `v2_overview.png` (toàn cảnh từ ĐN) và `v2_street_1..3.png` (3 cụm nhà vùng chi tiết dày nhất, cách nhau ≥ 90 m, camera ~6 m cao: nhìn thẳng mặt tiền / xiên dọc phố / cận cảnh tầng trệt + dây). Chạy: `... build_city.py -- preview` (~4 phút).

## Bản đồ
`look`, `render`, `main`

## Liên quan
zone (đọc `prep.pkl`: `detail`, `levels`, `c`), assets glb

## Được dùng bởi
build_city.py (step_preview)
