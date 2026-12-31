# roofobs.py

Cập nhật: 2026-12-31

**Mục đích**: áp loại + màu mái quan sát được (sidecar của `roof_colours.py`) vào lô nhà. Thuần Python, không rút rng.

## Công tắc
- Không đặt `ROOFCOL` (hoặc `0`) = hình giống hệt từng byte như trước.
- `ROOFCOL=1` → `data/raw/roofcol/<vùng>.json` (CHƯA có file này); `ROOFCOL=<đường dẫn>` → file đó. `ROOFCOL_MIN` (0,5) = độ tin tối thiểu của lô.
- Ship được CHỈ khi `_meta.ship` đúng là `true` và nguồn không phải `esri`; còn lại (thiếu trường = không ship) → cảnh báo "LOCAL PREVIEW ONLY" và bị chặn (dưới).

## Chặn ship (2026-12-31)
- `blocked(rid, target, *dirs)` → lý do / None; `guard()` = `SystemExit`. Chỉ `web/assets/**` bị chặn: sidecar đang bật không ship được, HOẶC một build dir trong `dirs` mang dấu không ship (kể cả khi đã tắt cờ).
- Gọi ở: `build_city.py` (đầu `main` và trong `step_trees/export/near/props/tiles` với `data/work/cells`; `tile_main` khi `--stage` nằm trong web/assets), `makeregion/publish.py` (mọi `tiles/<t>` của stage).
- Xem trước bằng file Esri: dựng theo ô vào data/work (`-- --region ha-noi --tiles … [--stage <dir>]`). Đường v1 (`export`/`near`/`props`/`tiles` → web/assets) bị từ chối.

## Dấu dựng lại (`roofcol.json` trong build dir)
- `{sig, ship, source}`; không có file = dựng không dùng mái quan sát. `sig` = hash(bytes sidecar + `ROOFCOL_MIN`), '' khi tắt / không có dữ liệu.
- `stale(rid, dir)` = dấu khác `sig` đang bật (bật/tắt/đổi file → dựng lại; tắt + ô cũ chưa từng đánh dấu → vẫn hợp lệ). `stamp(rid, dir, keep=False)`: `keep=True` khi nội dung cũ còn sót (sig khác → `mixed`, dấu không ship giữ nguyên).
- Nơi ghi: `data/work/<vùng>/tiles/<t>/`, `<stage>/regions/<vùng>/tiles/<t>/`, `data/work/cells/`. `publish` không chép file này.

## Bản đồ
- `load(rid)` (đọc lại khi file đổi; gắn `cm` = `_meta.cell_m` vào từng nhà), `lot_vote(entry, ring)` (ô `cm` m có tâm trong lô; conf = tỉ phần loại thắng × độ phủ × độ thuần).
- `apply(lot, data)`: đặt `lot["_obs"]`, đổi `rtype` (t/r: mái bằng → dốc ngói/tôn, mái dốc giữ nguyên kiểu; g/b → tôn; c → bằng; w: ngói → bằng). Giới hạn dốc như `roof_choice` (lồi, rộng ≥ 2,6 m, không phải nhà hiện đại / nhà `whole`). Loại `d` (dark) bị bỏ qua.
- `col(lot, default)`; `cls(lot)` (tên loại, None khi không có); `tint(lot, default)` (mái có texture của nhà `whole`, ×1,45 — `verify` bằng mắt).

## Kiểm
`data/work/t1231_roofcol/hash_lots.py` (12 tile, không cần Blender): tắt = `a4061276cd16b628` = trước khi sửa; bật (Esri) khác, 1335/2268 lô có quan sát, 486 đổi kiểu mái (số của bản trước khi bỏ loại dark).

## Giới hạn
Shader `web/src/buildingmat.js` `roofBase` còn pha màu về bảng của nó (mái bằng 55 % về xám, tôn 35 % về 1 trong 4 màu theo seed, ngói 30 %) → màu quan sát bị nhạt đi; chưa sửa web.

## Liên quan
roof_colours.py (hợp đồng sidecar), bldg.py, massing.py, citygen.py, build_city.py.

## Được dùng bởi
bldg.py (`make_lots`, `lot_roof`, `tube_flat_roof`, khối lùi), massing.py (`tum`), citygen.py (`gen_building`), build_city.py (`_gen_id`, `GEN_FILES`, `guard`/`stale`/`stamp`), makeregion/steps.py (`tile_state` → `stale`), makeregion/publish.py (`blocked`).
