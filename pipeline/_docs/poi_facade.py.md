# poi_facade.py

Cập nhật: 2026-12-23

**Mục đích**: POI (OSM + Overture conf ≥ 0,8) → lớp mặt tiền tầng trệt cho từng nhà OSM, ghi `data/raw/poi/<vùng>.json`; phía chạy (`table`, `code_at`) cho bldg.py/citygen.py. Chỉ "cảm giác" chung (D25), không tên/ngành cụ thể.

## Bản đồ
- Bảng ánh xạ `OSM_SHOP/OSM_AMEN/OSM_TOUR/OV_BASIC` (từ experiments/realdata/s19), `cls_osm`, `pick` (luật ưu tiên tầng trệt), `ensure_sources`/`fetch_osm`/`fetch_overture`, `load_pois` (mét Blender qua geo.to_blender), `assign` (lưới 20 m, pip rồi gần nhất ≤ 5 m; nhà > 300 m² → `big` + `pts`), `build`, `table`, `code_at(entry, ring|pt)`, `check` (độ phủ toàn bbox + dãy Đinh Tiên Hoàng tập A).

## Số liệu (2026-12-23)
4.668 POI dùng (OSM 2.125, Overture ≥0,8 2.543). Nhà có lớp: 2.004/7.424 (27 %; nhà 25–300 m²: 1.545/4.769 = 32,4 %); 288 toà lớn có pts. Lớp: eatery 929, glass 494, hotel 297, office 114, shutter 104, civic 66. Đinh Tiên Hoàng tập A: 9/10. Cách cũ của nghiên cứu (POI cho MỌI nhà trong 5 m) = 47,4 % — cao hơn vì một POI tính cho cả nhà bên cạnh.

## Liên quan
osmdata.py (load_buildings, pip, ring_dist), geo.py, region.py, bldg.py, citygen.py; README mục "Hợp đồng lớp mặt tiền theo POI".

## Được dùng bởi
bldg.py, citygen.py, preview_poi.py


## D31/D29 hook (2026-12-24)
Hook D29 số 3: `build` gọi `use_region_osm(region)` (osmdata đọc snapshot gốc của vùng, không phải mặc định ha-noi; vùng khác ha-noi phải có snapshot riêng). `region_bbox` của vùng khác ha-noi lấy bbox snapshot đầu tiên. ha-noi cho đúng từng byte `data/raw/poi/ha-noi.json`.
