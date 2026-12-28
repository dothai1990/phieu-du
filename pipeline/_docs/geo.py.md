# geo.py

Cập nhật: 2026-12-21

**Mục đích:** phép chiếu lat/lon → mét dùng chung cho mọi script dựng asset (SPEC "Hợp đồng"). Python thuần, chạy được trong Blender.

**Vào/ra:** `class Region(origin)` (D18/P2; `origin` = `(lat, lon)` hoặc `{"lat","lon"}`) với `to_scene(lat, lon, y)` → (x, y, z) không gian glTF/three.js (+X Đông, +Y lên, −Z Bắc), `to_blender(lat, lon, z)` → (x, y, z) Blender (Z lên, +Y Bắc), `east_north()`, `from_scene(x, z)` (ngược), thuộc tính `lat0/lon0/m_per_deg_lat/m_per_deg_lon`. Hàm cấp module cùng tên = `Region(ORIGIN_LAT, ORIGIN_LON)` (vùng ha-noi), giữ hằng `ORIGIN_LAT/LON` (tâm hồ 21.0288, 105.8525), `BBOX`, `WATER_Y = −0.6`, `M_PER_DEG_LAT/LON`.

**Logic / vì sao:** mặt phẳng tiếp tuyến tại gốc, bán kính kinh tuyến + vòng thẳng đứng của WGS84. Sai số < 1 cm trong bbox 1,5 km → không cần pyproj (Blender không có sẵn). Hàm cấp module ủy quyền cho `Region` cùng công thức nên kết quả GIỐNG TỪNG BIT như trước P2 (kiểm 2003 điểm trong `check_region.py`) → landmarks/pigeon/characters không phải sửa. Vùng mới = `Region(origin riêng)` (`region.load(id).geo`).

**Lưu ý:** đổi gốc tọa độ của một vùng = phải dựng lại MỌI asset của vùng đó. Kiểm tra 2026-12-17: góc bbox NE → (623.7, 0, −741.8), xuôi–ngược khớp.

## Bản đồ
- Hằng số · `class Region` (`east_north`, `to_scene`, `to_blender`, `from_scene`) · `_HANOI` + hàm cấp module

## Liên quan
- `docs/SPEC.md` mục "Hợp đồng"; `docs/D18_PLAN.md` 2.1; `pipeline/region.py` (tạo `Region` từ `regions/<id>.json`); `pipeline/check_region.py` (kiểm đồng nhất)

## Được dùng bởi
- `pipeline/build_city*.py`, `pipeline/landmarks/*`, `pipeline/osmdata.py`, `pipeline/region.py`, `pipeline/tiles.py`; web chỉ dùng kết quả.

**2026-12-23 (D29)**: `pipeline/regionsetup/propose.py` dùng `Region(origin)` (`east_north`, `from_scene`) để dựng khung vùng đề xuất.
