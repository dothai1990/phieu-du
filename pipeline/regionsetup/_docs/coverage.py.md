# coverage.py

Cập nhật: 2026-12-23

**Mục đích**: gợi ý nhanh vùng phủ dữ liệu cho một khung ứng viên (D29 "tự kiểm vùng phủ"), chỉ kiểm rẻ.

**Vào/ra**: `hints(bbox, country_code, query_osm=True)` → `{area_km2, osm{buildings, with_levels, with_height, shops, food_services, height_tag_share, density_per_km2 | error}, sources{…: yes/no/partial/unknown}, height_order[], flags[], attribution[]}`. `osm_counts(bbox)`. Chạy riêng: `python -m pipeline.regionsetup.coverage S W N E [cc]`.

**Logic / vì sao**:
- Một truy vấn Overpass gồm 5 `out count` (nhà, nhà có `building:levels`, có `height`, `shop`, quán ăn/ngân hàng/thuốc) trên cả khung — rẻ, không tải hình. Cache `overpass.json` theo nguyên chuỗi truy vấn; lỗi thì thử mirror kế.
- Google Open Buildings 2.5D: theo mã nước (Đông Nam Á, Nam Á, châu Phi, Mỹ Latinh — `verify` từng nước ở sites.research.google/open-buildings). GBA LoD1: toàn cầu (CC BY-NC 4.0, chỉ phi thương mại — D30). Overture buildings: có (chiều cao chỉ chép OSM), Places: dùng confidence ≥ 0,8. Mapillary: "unknown (needs token)".
- Thứ tự chiều cao: `osm > google_25d (nếu phủ) > gba > guess` (đúng combo vòng 2).
- Cờ: theo nước (`COUNTRY_FLAGS`: cn GCJ-02 + OSM thưa, kr, kp, jp PLATEAU, vn hiệu chỉnh Google h = 1,81 + 0,80·g); mật độ nhà OSM < 300/km² → thiếu footprint; ≥ 30 % nhà có tag chiều cao → ưu tiên OSM.

**Lưu ý**: mẫu thật (2026-12-23): Hồ Gươm 1,5 km: 7.862 nhà, 1,9 % có tag cao; Notre-Dame Paris: 75 % có tag; Tây Hồ Hàng Châu 3 km: 141 nhà/km² (thưa). Danh sách nước của Google là kiến thức tĩnh, chưa kiểm từng ô.

## Liên quan
`net.py`, `docs/research/realdata_feasibility.md` (nguồn, giấy phép), `docs/SPEC.md` D29/D30

## Được dùng bởi
`propose.py` (`hints`)

**Cập nhật: 2026-12-23 (sửa theo Opus review)**: `_trim_counts` trả None khi Overpass hết giờ (có `remark` hoặc < 5 count) → không cache kết quả thiếu.
