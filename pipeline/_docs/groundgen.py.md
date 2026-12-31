# groundgen.py

Cập nhật: 2026-12-21

**Mục đích**: Sinh lớp mặt đất: dải đường + lề kerb (bỏ đoạn chồng đường khác/ trên nước), cỏ, nền khoét hồ, nước `Water`, kè đá + gờ quanh hồ và đảo.

## Bản đồ
`ROADS` (bề rộng/độ cao/vật liệu), `build_ground_buckets`, `base_ground`, `cell_of/cell_name`

## Liên quan
osmdata.py, citygen.Soup

## Được dùng bởi
build_city.py, trees.py (ROADS, on_water)

**2026-12-21 (D18 P3a)**: thêm phần cắt theo rect tile: `clip_seg/clip_polyline` (cắt polyline đúng rect trước khi `resample`), `clip_poly_rect` (Sutherland–Hodgman cho tam giác), `build_tile_ground(roads, lake, green, rect, tess, cell0)` (đường + lề + cỏ của MỘT tile → {ô: Soup}, mọi mảnh trong 4 ô của tile), `tile_base(rect, lake, tess)` (rect − hồ + đá đảo, tam giác hóa rồi cắt theo rect), `water_embankment(lake)` (tách khỏi `base_ground`, dùng cho `features/water.glb`; `base_ground` v1 giữ nguyên kết quả). rect = (x0,y0,x1,y1) mét Blender. Dùng bởi tilebuild.py.

## Đường phố thật (D31, 2026-12-23)
- Chỉ đường dựng THEO TILE (`build_tile_ground`) đổi; v1 `build_ground_buckets` giữ nguyên.
- Đường có lề (`KERBED`) đi qua `_street`: mặt đường THẤP (`ROAD_Z` 2,5–4,5 cm theo hạng, giữ thứ tự chồng), mui giữa tới 6 cm (phẳng trong ngã tư), mỗi bước 4 m = 2 quad (trái/phải tim). Bó vỉa đá: mặt đứng từ mặt đường lên `KERB_TOP` 0,16 m + mặt trên rộng `KERB_W` 0,18 m. Sau bó vỉa là dải vỉa hè nâng `APRON_W` 1,4 m ở `APRON_H` 0,15 m + mặt đứng ngoài xuống 0 (bỏ khi đè đường khác / hồ).
- Dữ liệu cho shader nhựa (web/src/groundmat.js `patchAsphaltMaterial`): UV = ((s − 72·floor(s_i/72))/4, t/4), s = mét dọc way OSM (giống nhau mọi tile), t = mét ngang (+ trái). COLOR_0 (byte sRGB, build_city lưu tuyến tính): R = 52 + 6·(dj+2) (dj = m tới miệng ngã tư), G = 52 + 6·dz (dz = m tới vạch qua đường OSM), B = 52 + 3·(hwIdx·6 + mode) ≤ 193 (`MARK_HW`, `mark_mode`). Đường cũ R=G=B ≥ 224 → web giữ kiểu v2.
- `mark_mode` theo OSM: primary/secondary: một chiều → làn + mép (5), lanes ≥ 4 → tim liền + mép (3), còn lại tim đứt + mép (2); tertiary: hai chiều tim đứt (1), một chiều lanes ≥ 2 → làn (4); residential/service/phố cổ: không vạch (0).
- `street_events`: ngã tư = nút OSM chung có ≥ 3 nhánh (hai way nối đuôi = cùng phố); vạch qua đường = way `footway=crossing` cắt tim đường (thêm đỉnh đúng chỗ đó). Way `crossing` không còn trải gạch ngang đường; lối đi bộ nằm đè lòng đường/bó vỉa bị bỏ đoạn đó.
- Lớn thêm: Ground ~+20 KB/tile (0_-1: 24→45 KB, -1_-1: 26→46 KB), tam giác Ground +50–65 %.
- 2026-12-29 (D32): `road_w(r)` = bề rộng một way, NGUỒN DUY NHẤT (ruy băng, lề, cột, cây, xe, biển, kiểm): OSM `width` (2,5–30 m) > `lanes`×3,5+1,5 m (đã nâng từ 3+1 cùng ngày: OSM đếm thiếu làn, xe máy) > mặc định hạng trong `ROADS`; làm tròn về bậc `ROAD_STEPS` (= 2×`MARK_HW`, shader biết đúng nửa rộng → rãnh/vạch khớp lưới), chặn dưới `ROAD_MIN`, chặn trên mặc định hạng. Lý do: secondary luôn 11 m → Lê Thái Tổ hai chiều tách làn bị 2×11 m chồng nhau. `mark_mode`: tertiary < 7 m hoặc tên phố cổ (`OLD_QUARTER`) = không vạch; tertiary một chiều chỉ vạch làn khi lanes ≥ 3. Kiểm: data/work/fix_1229/roads/verify_widths.py. Chưa dựng lại vùng.

- 2026-12-29 (main): header comment corrected (Lê Thái Tổ 9 m / 5 m by lanes; kerb steps where lanes change).
- 2026-12-30: `_street`: đỉnh apron sát lề mang màu `kerb_mark` (205,205,232) thay `acol` (205,205,208) = dấu "sát lề" cho web/src/groundmat.js (`?gtex`). Hình học và `road_w` không đổi; cần dựng lại vùng mới thấy.

## 1231
`road_w(r)` trả `r["w"]` trước tiên (bề rộng ép theo khe giữa tường, do [road_clear.py.md](road_clear.py.md)).
