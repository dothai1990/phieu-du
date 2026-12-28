# fetch_textures.py

Cập nhật: 2026-12-19

**Mục đích**: Tải vật liệu CC0 ambientCG 1K (Color + NormalGL) vào data/raw/textures/<alias>/; và (2026-12-18) xuất bộ nền cỏ cho web vào `web/assets/ground/`.

## Bản đồ
`MAP` alias→ID ambientCG (thêm `grass_a`=Grass004, `grass_dry`=Grass003, `dirt`=Ground037 cho shader cỏ; `grass`=Grass001 vẫn dùng cho thành phố), `get()` (retry), giải nén zip; `export_web_ground()`: ghi `web/assets/ground/{grass_a,grass_b,grass_dry,dirt}.jpg`, `grass_a_nor.jpg`, `ground.json` (màu trung bình tuyến tính từng lớp, nguồn). Chạy lại an toàn (bỏ qua alias có `.done`, ghi đè file xuất).

## Liên quan
- web/src/groundmat.js (đọc `web/assets/ground/*`), docs/research/textures.md

## Được dùng bởi
build_city.py bước tex; docs/research/textures.md; web (qua file xuất)
