# OSM coverage — bbox 21.0215,105.8455,21.0355,105.8585

Cập nhật: 2026-12-17 (Overpass, bản dữ liệu `2026-12-17T11:29Z`). Nguồn: © OpenStreetMap contributors (ODbL). Cache: `data/raw/osm/*.json`.

| Lớp | Số lượng | Ghi chú |
|---|---|---|
| Nhà (`building`) | 7.425 (7.413 way + 12 relation) | khớp số đã biết; thêm 128 `building:part` |
| …có `height` | 15 (+ vài part) | dùng đúng giá trị |
| …có `building:levels` | 158 | × 3,3 m |
| …còn lại | ~7.250 | đoán theo luật D4, seed = OSM id: <150 m² → 2–5 tầng, <600 m² → 3–6, <2000 m² → 4–8, lớn hơn → 5–11 |
| …có `name` / `addr:*` | 207 / 417 | không dùng (không in tên thật lên biển hiệu) |
| …có `roof:shape` / `building:material|colour` | 3 / 6 | bỏ qua; màu và loại mái chọn ngẫu nhiên có seed |
| Đường (`highway`) | 1.537 way: footway 622, residential 237, tertiary 212, service 212, secondary 180, primary 20 … | chỉ 2 way có `width`, 571 có `lanes` → bề rộng đoán theo loại đường (bảng `ROADS` trong `groundgen.py`) |
| Nước | 4 phần tử: hồ Hoàn Kiếm (relation 198437, 2 đảo: Tháp Rùa ~526 m², Ngọc Sơn ~1.766 m²), bể nước, đài phun nước | hồ ≈ 113.600 m² |
| Xanh | 182 vùng: 161 `landuse=grass`, 21 park/garden (tổng ≈ 84.300 m²) | có cả `natural=grassland`, `leisure=pitch` |
| Cây (`natural=tree`) | 830 node | **không** có `height`, `species` → chiều cao/loại cây sinh ngẫu nhiên có seed |
| Công trình (`landmarks` lớp) | 506 phần tử (khách sạn 304, nhà trọ 71, nơi thờ tự 37, tượng/đài…) | chỉ dùng tọa độ Tháp Bút, Đền Ngọc Sơn, Cầu Thê Húc, Tháp Rùa để loại nhà OSM trùng với `landmarks.glb` |

## Thiếu / hạn chế
- Hầu hết nhà không có chiều cao thật → toàn bộ độ cao là đoán (đã ghi `hsrc` = guess/levels/height trong `prep.pkl`).
- Không có dữ liệu vỉa hè (`sidewalk`), làn đường, vạch kẻ, biển hiệu, cây xanh phân loại; mái nhà chỉ 3 nhà có `roof:shape`.
- `building:part` (128) chỉ dùng để lấy `height`/`levels` cho nhà mẹ, không dựng riêng.
- Relation nhà (12): chỉ lấy vòng ngoài, bỏ lỗ sân trong.
- Đảo hồ và vùng quanh Đền Ngọc Sơn/Tháp Bút/Cầu Thê Húc: nhà OSM bị loại (dành cho `landmarks.glb`).
- Cầu/bến đi trên mặt hồ (footway/bridge qua nước) bị bỏ: mặt đường không vẽ trên nước.
