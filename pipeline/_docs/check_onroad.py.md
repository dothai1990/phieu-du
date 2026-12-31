# check_onroad.py

Cập nhật: 2026-12-31

**Mục đích**: Đếm vật đặt tự động đứng trên lòng đường / vạch qua đường / sát mặt nhà. Chỉ đọc, thuần Python.

## Dùng
`python pipeline/check_onroad.py [--tiles DIR] [--work DIR] [--roads-work DIR] [--near] [--poles] [--json OUT] [--top N] [--only a_b,c_d]`
- Mặc định đọc tile đã xuất bản `web/assets/regions/ha-noi/tiles/<t>/{trees,bikes,props}.json` + `data/work/ha-noi/tiles/<t>/{trees_debug.json,prep.pkl}`.
- Dựng riêng: `--tiles data/work/onroad_1228/work/ha-noi/stage/regions/ha-noi/tiles --work data/work/onroad_1228/work/ha-noi/tiles --only <tile,...>`.
- Bảng theo lớp: tổng / trên nhựa / trên vạch qua đường / thân nghiêng ra nhựa > 0,3 m / cách mặt nhà < 1,5 m, rồi 20 vị trí tệ nhất (x,z cảnh, tile, lớp, id).
- Lớp: `tree_<osm|row|park|infill|shore>`, `bike`, `roofprop`, `near_<NoCol|Clut|ClutW>_<low|high>` (`--near`: ô 1 m có hình học lớp near ở cao 0,1-4,5 m nằm > 0,25 m trong nhựa; đếm theo ô, không phải theo vật), `pole` (`--poles`: chạy `wires.build` chỉ-đọc; agent cột điện sở hữu wires.py).
- `solid_landmark` / `solid_building` (1231): m² nhựa nằm dưới hình học công trình / vòng nhà (`road_clear.overlap`); exit 1 khi 1 công trình > `--max-lm` (2,5 m²) hoặc tổng nhà > `--max-bld` (400 m²). `--solid-only` chỉ chạy phần này; `--fitted` = OSM + road_clear.json (trước khi dựng lại). Thay mục `landmark` bbox cũ.
- Dải giữa/đảo không nằm trong dải nhựa nên không tính. Xe máy: tâm + hai đầu xe. Cây thân nghiêng: `roadmask.lean_points` dưới 4,5 m.

## Liên quan / được dùng bởi
roadmask.py, osmdata.py, tiles.py. Kết quả trước/sau: `data/work/onroad_1228/README.md`.
