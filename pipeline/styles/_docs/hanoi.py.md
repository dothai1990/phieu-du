# styles/hanoi.py

Cập nhật: 2026-12-21 (D18 P3b)

**Mục đích**: Phong cách Hà Nội = các bảng số `bldg.py` và `trees.py` từng giữ ở đầu file, gom một chỗ (không đổi hình). Vùng chọn bằng khóa `style` trong `pipeline/regions/<id>.json`; `styles.load(name)` nạp module.

## Bản đồ
- Nhà: `GHT`, `FRENCH_STREETS`, `WALL_PAL`, `TON_COLS`, `TILE_COLS`, `FLAT_COLS`, `FLOORS`, `MOD_BIG`, `MOD_SMALL`, `mix(x, y)` (trọng số 5 kiểu nhà theo vị trí; `bldg.mix_at` đưa vào điểm đã nhiễu).
- Cây: `HRANGE`, `NVAR`, `CROWN_R`, `STREETS`, `DEFAULT_STREET`, `LAKE_MIX`, `LAKE_EDGE`, `PARK_MIX`, `BIG_CROWN`, `PARK_MAX_LAKE`, `SHORE_OFFSET/STEP`, `PARK_STEP`, `INFILL_STEP`, `INFILL_KEEP`, `SPACING`, `RANK`.
- `NAME`, `VERSION` (tăng khi đổi số). Chưa ở đây: bảng màu kit/neardetail/texgen (chủ khác).

## Liên quan
Dùng bởi: bldg.py (`use_style`), trees.py (`use_style`), check_trees.py (`SPACING`, `RANK`). `tilebuild.use_style(rc)` gắn theo `rc.style`. Dựng tile: `build_city.GEN_FILES` có file này nên đổi số = `gen` đổi.

## BH5 (2026-12-22)
`VERSION` 2. Màu tường nhà phố giảm bão hòa (`SAT`: nhà ống/tập thể x0,82, cũ/Pháp x0,84, modern x0,88) bằng `desat()` ngay khi nạp module; nhà modern thêm `MOD_EXTRA` (đá ấm, đất nung, than, kính xanh lục/lam, trắng ngà, cát). `BH5=0` trả bảng cũ.
- 2026-12-30: thêm `OLD_QUARTER` (hộp x/y Blender, phía bắc hồ) và `OQ_PAL` (sơn phố cổ); đọc bởi `bldg.py`, `wires.py` (`use_style`). Khu Pháp giữ `WALL_PAL`.
