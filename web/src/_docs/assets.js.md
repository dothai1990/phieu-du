# assets.js

Cập nhật: 2026-12-19 (thêm nearDetail/props/roofProps)

Nạp manifest.json, city/landmarks/pigeon/colliders .glb (meshopt, Draco, KTX2) và trees.json; đóng băng mesh tĩnh; gộp mesh thành phố thành tile vẽ; tách mesh Water.

## Bản đồ
- loadAssets(): file có trong `manifest.files` nạp đúng tên; vai trò không liệt kê thì dò tên mặc định bằng HEAD (`exists`)
- fileMap(), attributionList()
- tameMaterial(m): sàn độ nhám 0.55 cho vật liệu không kim loại (kính 0.2, vật liệu tên gold/metal/steel/tin 0.35), `metalness` tối đa 0.1 trừ kim loại thật, để tường không bóng như nhựa khi có ánh sáng HDRI; `prepareStatic` gọi cho mọi vật liệu
- prepareStatic(): đóng băng ma trận, cờ bóng; mesh có tên chứa `collider` thì `visible=false` (vẫn va chạm)
- mergeTiles(root, {cell=100, tile=300}): gộp mesh `Bldg_<ix>_<iz>[_k]` / `Ground_<ix>_<iz>[_k]` theo (tile, vật liệu, loại) bằng mergeGeometries -> mesh `BldgTile_*` / `GroundTile_*` (`userData.renderOnly`). Mesh gốc ẩn, bỏ thuộc tính normal/uv/color (chỉ giữ position + index cho BVH). Lớp phủ đất (M_grass/M_pavement/M_asphalt) dùng vật liệu sao chép có polygonOffset để không z-fight với Ground_Base
- extractWater()

## Liên quan
- trees.js, vendor loaders, BufferGeometryUtils
- main.js: gọi `prepareStatic(city)` rồi `mergeTiles(city)` (thứ tự quan trọng: cờ bóng của tile do mergeTiles đặt); `?tiles=0` bỏ gộp để so sánh
- water.js: `lake.reflectionHide` nhận danh sách tile (GroundTile_* và tile xa hồ) để bỏ khỏi pass phản chiếu
- world.js: BVH dựng từ mesh gốc ẩn

## Được dùng bởi
- main.js

## Ghi chú
- Mesh tên chứa `_NoCol`: assets.js vẫn gộp vào tile nếu tên khớp `Bldg_/Ground_<ix>_<iz>` (chỉ để vẽ); loại khỏi va chạm làm ở main.js (`isNoCol`).
- Manifest có `files` vẫn nạp đúng file liệt kê; vai trò thiếu (vd `colliders`) thì HEAD thử tên mặc định. Chrome in 1 dòng 404 trong console cho file tùy chọn không tồn tại (không tránh được bằng HEAD); thêm file vào manifest để hết dòng này.
- Thêm vai trò `treeModels` (trees_models.glb). `files[role]` là chuỗi hoặc `{file}`.

- 2026-12-18: manifest có mục `files` thì là nguồn duy nhất: vai trò không liệt kê (hoặc `null`, vd `colliders`) KHÔNG dò bằng HEAD nữa -> hết 404 colliders.glb. Không có manifest thì vẫn dò tên mặc định.

**2026-12-18 (D23)**: `mergeTiles` giữ thuộc tính `_ba`/`_bl` trên mesh vẽ (tile) và bỏ ở mesh va chạm; vật liệu `M_bfacade`/`M_broof` được `buildingmat.js` vá trước khi gộp.

- 2026-12-18 (vòng 1–4): thêm vai trò `nearDetail` (`near_detail.glb`), `props` (`props.glb`), `roofProps` (`roofprops.json`, nạp bằng `fetchJson`); khi manifest có mục `files` thì chỉ nạp vai trò được liệt kê. `mergeTiles` bỏ thêm `_ao` ở mesh va chạm nhưng GIỮ ở tile vẽ (mergeGeometries cần cùng tập thuộc tính: `setupAO` điền 1.0 cho mesh thiếu). Tiêu thụ ở neardetail.js, props.js, main.js.

## D18 (Cập nhật: 2026-12-21)
- Mới: `createGltfLoader(renderer)` (loader dùng chung Draco/KTX2/meshopt), `fetchManifest`, `loadRegion(manifest, params)` (`?regionUrl=` > `manifest.regions[?region=|defaultRegion]` > `regions/ha-noi/region.json`; file trong region.json tương đối thư mục của nó), `loadRegionFeatures` (water.glb + landmarks.glb), `loadAssets(..., {skip})` (vai trò bỏ qua khi stream), `isNoCol`, `mergeTileSteps(root, key, getMat, sink?)` (`sink(cls, mat, geometry, name)` nhận từng nhóm gộp thay vì thêm mesh vào root: dùng bởi batch.js; generator: `mergeTiles` cho 1 file tile; ô gốc thành bản va chạm vô hình chỉ position+index, ô `_NoCol` bị bỏ), `disposeTree(root)` (BVH + geometry).
- `extractWater` gộp MỌI mesh `Water*` (trước: chỉ cái đầu). `mergeTiles` (v1, tile 300 m) giữ nguyên.

**Cập nhật: 2026-12-23**: hai danh sách bỏ thuộc tính của bản va chạm thêm `_gi` (D31).

**2026-12-24 (xe máy + kính + cây ship): **thêm role `bikes` (`bikes.glb`, DEFAULTS, rolesByName, result, jobs) cho `new Bikes(assets.bikes)`.
