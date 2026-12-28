# write_manifest.py

Cập nhật: 2026-12-23

**Mục đích**: Ghi web/assets/manifest.json từ các file đang có (landmarks/pigeon chỉ liệt kê nếu tồn tại).

## Bản đồ
`FILES`, `height_credits`, `main`

## Liên quan
geo.py

## Được dùng bởi
build_city.py (cuối export); chạy lại tay sau khi agent khác xong

- 2026-12-18: vai trò thiếu file ghi `null` (vd `colliders: null`) để web khỏi dò.

- 2026-12-18: thêm vai trò `nearDetail` (near_detail.glb), `props` (props.glb), `roofProps` (roofprops.json).

**2026-12-18**: thêm vai trò `facadeAtlas` (`web/assets/facade_atlas/{albedo.jpg, albedo_2k.jpg, normal.jpg, meta.json}`, ghi cả byte vào `totalBytes`) + dòng attribution "Ảnh cửa và mặt tiền (Wikimedia Commons, bản phái sinh CC BY-SA 4.0): <tác giả (giấy phép)>" sinh từ `meta.json` (web nhận ra từ "cửa"/"facade" để không in thêm dòng tín dụng thứ hai).

- 2026-12-21: manifest.json ghi LF.

**2026-12-21 (D18 S1)**: manifest v2 chồng lên khóa v1 (`files`, `bbox`, `coordinates`, `cell`, `totalBytes` giữ nguyên): `version:2`, `defaultRegion`, `regions[]`, `shared{treeModels, props, facadeAtlas, materials, env, ground, groundHi}`, `characters`. Hàm `v2()` gọi `tiles.build_region` (dựng `regions/<id>/region.json` từ các `tile.json`) cho mỗi `web/assets/regions/<id>/tiles/`. Tile KHÔNG vào `files` (installer v1 chỉ kiểm khóa v1; phần tile do `install.py` kiểm theo `regions[]`). Chạy lại không cần Blender. Cập nhật: 2026-12-21

**2026-12-23 (D30)**: `height_credits()` đọc `_meta.counts` của mọi `data/raw/heights/*.json` (trừ `calib_*`) và thêm dòng ghi công Google Open Buildings 2.5D (CC BY 4.0, Sirko và cs. 2023) khi có nhà `google`, GBA LoD1 (CC BY-NC 4.0, TUM) khi có nhà `gba`; thêm trước `v2()` nên `regions/<id>/region.json` cũng có.

**Cập nhật: 2026-12-23 (sửa theo Opus review)**: `height_credits` chỉ đọc sidecar do `pipeline/regions/*.json` (`heightsSidecar`) chỉ định, đóng file đúng cách.


## D31/D29 hook (2026-12-24)
Hook D29 số 1: chỉ ha-noi nhận attribution của manifest khi dựng `region.json`; vùng khác dùng attribution trong config (cùng byte với bản dựng stage).

**2026-12-24 (xe máy + kính + cây ship): **`FILES` thêm role `bikes` (bikes.glb, 618 KB) và `shared.bikes`; dòng công đổi thành "Textures, vỏ cây, ảnh lá: ambientCG.com (CC0)". Đã chạy lại manifest (trước đó lưu ở data/work/rebuild_1224/manifest.before_bikes.json).
