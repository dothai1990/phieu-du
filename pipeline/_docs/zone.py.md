# zone.py

Cập nhật: 2026-12-23

**Mục đích**: Chiều cao nhà theo SPEC D4, loại nhà trùng công trình biểu tượng/hồ, chọn nhà 'vùng chi tiết' + cạnh mặt tiền.

## Bản đồ
`levels_of`, `load_heights`, `configure`, `prepare`, `classify`; `HEIGHTS` (sidecar D30), `TUBE_AREA`=150, `TUBE_MIN_FLOORS`=2, `SLIVER_AREA`=40/`SLIVER_MAX_FLOORS`=6, `H_MAX`=120; hằng `STREETS`, `LAKE_NEAR`=110 m, `FACE_DIST`=20 m, `LANDMARK_CUT`

## Liên quan
osmdata.py, heights_sidecar.py (ghi sidecar), regions/<id>.json (`heightsSidecar`)

## Được dùng bởi
build_city.py (step prep), tilebuild.py, seam_check.py, preview.py, heights_sidecar.py `--check`; bldg.py đọc `hsrc` (≠ "guess" = coi số tầng là dữ liệu)

**2026-12-21 (D18 P3a)**: `configure(region_cfg)` ghi đè `STREETS/LAKE_NEAR/FACE_DIST/WITHIN/MIN_EDGE/FACING_MIN` từ `detailZones[0]` (kit `facade-edges`) của `pipeline/regions/<id>.json` (thêm khóa `streets`); mặc định trong file = luật ha-noi cũ nên v1 không gọi configure vẫn như trước. Kiểm: prepare+classify cho đúng 175 nhà chi tiết với/không configure. `wires.py` đọc `Z.STREETS` lúc gọi nên theo cấu hình.

## D18 P3b (2026-12-21)
`LANDMARK_CUT` chuyển vào `regions/<id>.json` → `landmarks.cut` = [[tên, x, y, r], ...] (x Đông, y Bắc, mét); `configure(rc)` đọc, mặc định `[]` — mọi đường dẫn phải gọi `configure` trước `prepare` (build_city v1 `step_prep` đã thêm).

## D30 chiều cao theo dữ liệu (2026-12-23)
- `configure(rc)` gọi `load_heights(rc.raw["heightsSidecar"])` (đường dẫn tương đối gốc repo; thiếu khóa → `HEIGHTS = {}`; thiếu file → in nhắc lệnh và dùng đoán). Module chưa configure → `HEIGHTS = {}` = hành vi v1.
- `levels_of`: thứ tự `height` → `building:levels` → **sidecar** → đoán theo seed. Nhánh sidecar: kẹp [3,9; 120] m; nhà < 150 m² (nhà ống) ≥ 2 tầng (7,2 m); mảnh < 40 m² ≤ 6 tầng (20,4 m; 10 mảnh 11–35 m² cạnh tháp bị đọc 8–9 tầng do pixel 4 m trộn mái nhà bên); `levels = max(1, round((h − 0,6)/3,3))`; trả `src` = "google"/"gba". Tầng trệt/chiều cao tầng theo kiểu nhà vẫn do `bldg.lot_attrs` chia từ `H` và số tầng. Không thêm nhiễu: cùng sidecar → cùng kết quả.
- Dry-run (`python pipeline/heights_sidecar.py ha-noi --check`, 7.418 nhà giữ lại): OSM 178 (2,4 %), google 7.043 (94,9 %), gba 45 (0,6 %), đoán 152 (2,0 %). Cao TB 12,8 → 11,9 m, tầng TB 3,68 → 3,43; 69 % nhà đổi ≥ 1 tầng, 28 % ≥ 2. Tầng (trước → sau): 2: 1.050 → 1.349, 3: 2.298 → 3.114, 4: 2.507 → 2.083, 5: 1.322 → 507, 6–9: 201 → 307. Bất thường: 0 (h ≤ 0, > 120, nhà ống < 2 tầng). Bộ giữ riêng 42 nhà vòng 2 (thẻ bỏ đi): MAE 4,45 m / 1,26 tầng / 69 % ±1 tầng (đoán: 10,46 m / 3,17 / 29 %) — khớp vòng 2 (4,60 m với hệ số train; ở đây hệ số fit cả 157 nên lạc quan nhẹ).

## Hook công trình biểu tượng (2026-12-24)
- Thêm `LANDMARK_IDS = set()` (id nhà OSM của các công trình trong inventory). `configure(rc)` đọc `rc.landmarks["inventory"]` (đường dẫn từ gốc repo; thiếu file → in nhắc, không bỏ nhà nào): `items[].osm` "w<id>" → `int(id)`; "r<id>" → `id*10+j`, j 0..9 (khớp `osmdata.load_buildings`: relation = rel_id*10+k); "n<id>" bỏ qua. Mỗi lần configure đặt lại tập.
- `prepare()`: nhà có `id in LANDMARK_IDS` bị bỏ (đầu vòng, cạnh phép thử `LANDMARK_CUT`). Mảnh `building:part` chỉ dùng để gộp chiều cao vào nhà cha (không tự dựng hình): mảnh có tâm nằm trong nền nhà bị bỏ, hoặc id nằm trong `LANDMARK_IDS`, cũng bị bỏ — không gộp nhầm vào nhà khác.
- Đo (ha-noi, `data/work/landmarks/prep_count_hook.py`): 86 id → 66 nhà bị bỏ (7.418 → 7.352), 52 mảnh nằm trong nền các nhà đó; nhà còn lại không đổi (0 khác biệt).
