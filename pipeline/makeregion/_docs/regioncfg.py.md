# regioncfg.py

Cập nhật: 2026-12-23

**Mục đích**: nhận ra vùng có sẵn, chọn khung tọa độ (frame) và lập config vùng mới.

**Bản đồ**: `MATCH_M` 500, `FRAME_KM` 30, `STYLES`/`FALLBACK_STYLE`, `existing_regions`, `frame_of`, `match_existing(lat, lon)`, `nearest_frame`, `pick_style`, `snapped_box` (n×n tile quanh điểm, lùi 1 m vào trong), `make_config(cand, query, size_km, rid, …, regions, own_frame)`, `joins`, `write_config`, `candidate_near`, `synthetic_candidate`.

**Logic / vì sao**:
- Dùng lại vùng khi gốc cách ≤ 500 m hoặc điểm nằm trong bbox một area ("Hồ Gươm" cách gốc ha-noi 5 m).
- Vùng mới ≤ 30 km từ gốc vùng có sẵn → chép nguyên `origin` của vùng đó + `frame` (id tile toàn cục, bay liền). Tile đã thuộc area vùng khác cùng frame → bỏ, ghi `sharedTiles`; còn lại mỗi tile một area `tiles`.
- Snapshot OSM "base" = bbox + 100 m (giống ha-noi, để `base_osm_dir`, hồ, POI, chiều cao đọc đúng vùng). Detail zone mặc định giống luật ha-noi (chỉ gần hồ), `within` = khung vùng tính từ gốc.
- Khóa thêm không có trong schema `region.py` (bị bỏ qua): `frame`, `sharedTiles`, `heightsSidecar`, `makeregion`.

## Liên quan
`pipeline/regionsetup/propose.py` (`propose`, `slug`), `pipeline/region.py` (`RegionConfig`, `REGIONS_DIR`), `pipeline/geo.py` (`Region`), `steps.py`, `cli.py`.
