# check_poles.py

Cập nhật: 2026-12-28

**Mục đích**: đếm cột điện nằm trên mặt đường (nhựa) hoặc trên vạch qua đường; phải bằng 0. Không cần Blender.

**Cách chạy**: `python pipeline/check_poles.py [--region ha-noi] [--work DIR] [--tiles 0_1,1_1] [--before] [--near x,z[,r]] [--out f.json]` (Windows: `set PYTHONIOENCODING=utf-8`). Mỗi tile có `prep.pkl` trong `DIR/<region>/tiles`: chạy `wires.build` đúng cửa sổ/`own` của `tilebuild.step_wires`, lấy cột được ghi (`poles_out`), so với đường của prep: khoảng cách tới tim đường kerbed < nửa bề rộng (`groundgen.ROADS`, nhựa không tính vỉa) hoặc < 1,2 m tới đường `footway=crossing`. Thoát 1 nếu tổng > 0.
- `--before` = `wires.KERB_FIX=False` (đặt cột cũ) để lấy số trước. `--near` liệt kê cột quanh một điểm cảnh (x đông, z nam) kèm đường đang đè: dùng để tra ảnh chụp.

## Liên quan
wires.build (poles_out, KERB_FIX), groundgen (ROADS, KERBED, is_crossing), tiles.rect_of, region.load, zone.configure. Số 2026-12-28: trước 1065 cột / 393 trên mặt đường / 9 trên vạch; sau 797 / 0 / 0.
- 2026-12-29: nửa rộng lòng đường = `G.road_w(r)/2` (cùng nguồn với groundgen D32).
- 2026-12-30: kiểm thêm đèn đường (mặt đường/vạch; cách nút cây OSM < 0,8 m), exit 1 nếu có. 72 tile: 1121 cột 0 lỗi, 898 đèn (không clip) 0 lỗi.
