# props.js

Cập nhật: 2026-12-19

Đồ trên mái (bồn nước, bình NLMT, ăng-ten, chảo, bạt, cây, quần áo, dàn lạnh, thùng) bằng instancing. `props.glb` có node `Prop_<t>`; `roofprops.json` = `{"props":[{t,x,y,z,ry,s}]}` toạ độ cảnh.

## Bản đồ
- `RoofProps(gltf, list)`: mỗi loại lấy mọi mesh con (hình học bake theo node), nhóm vị trí theo loại + chunk 200 m, mỗi (phần, chunk) một `InstancedMesh` tĩnh; `s` là số hoặc [sx,sy,sz]; `t` có hoặc không tiền tố `Prop_`.
- `setQuality(q)`: ẩn chunk xa hơn 280 / 400 / 550 m (thấp/cao/tối đa), tính theo góc gần nhất của chunk.
- `update(camera)`: ẩn/hiện chunk theo khoảng cách; chỉ chunk < 110 m đổ bóng; re-bucket LOD (xem mục LOD).
- `warm(on)`.
- `stats()`: số instance near/far (debug).

## Liên quan
- buildingmat.js: `setRoofProps(true)` làm mờ đồ vẽ phẳng trên mái trong 300–450 m.
- main.js: thêm vào `stage.scene`, `lake.reflectionHide`; không va chạm.
- pipeline: `props.glb`, `roofprops.json`, manifest vai trò `props`, `roofProps`.

## Được dùng bởi
- main.js

## Ghi chú
Thiếu một trong hai file thì bỏ qua. `?props=0` tắt.

Cập nhật: 2026-12-18 — thêm `paintRange()` = [0.8, 1.15] × tầm hiện props; main.js đưa vào `setRoofProps` để đồ vẽ phẳng trên mái tan đúng chỗ props hiện.

## W1b
Cập nhật: 2026-12-21
- D18 W1b: `new RoofProps(gltf, null)` rồi `addTile(key, json)` / `removeTile(key)`: mỗi tile có InstancedMesh riêng, MỘT chunk cho cả tile (kể cả ~3 % đồ nằm quá biên tile; trước đây chia theo ô 200 m nên ra thêm ~40 % lượt vẽ so với v1), `removeTile` dispose buffer instance nhưng KHÔNG dispose hình học/vật liệu dùng chung (`this.parts`). `tiles` = key -> {chunks, count}.

## LOD theo khoảng cách (2026-12-24)
- `props.glb` có `Prop_<t>` (chi tiết) và `PropLod_<t>` (ít tam giác). `this.parts` = `t -> {near, far}`. Thiếu một trong hai (glb cũ, hoặc loại không có LOD) thì dùng cái có sẵn cho mọi khoảng cách (`far = null`, chunk không re-bucket, vẽ tĩnh như trước).
- Mỗi chunk (loại × tile) giữ `mats` (ma trận gốc, không đổi) và hai bộ đệm: near (`Prop_`) và far (`PropLod_`). Các mesh cùng bucket của mọi phần dùng chung một `InstancedBufferAttribute`; `im.count` = số instance trong bucket. Instance trong `LOD_D` m quanh camera dùng bản chi tiết, xa hơn dùng bản LOD.
- `LOD_D`: thấp 45 m, cao 70 m, tối đa 80 m (`setQuality(q)`). Trễ (hysteresis) `LOD_HYST` = 8 m: chi tiết -> LOD khi xa hơn D+8, LOD -> chi tiết khi gần hơn D-8; lần đầu phân loại theo D. Khoảng cách tính 3D từ camera.
- Re-bucket chỉ khi camera dịch > 4,5 m so với lần trước (hoặc đổi chất lượng), chỉ chunk đang hiện (`on`); chunk còn xa hơn D+8 và đã toàn LOD thì bỏ qua cả vòng lặp. Chỉ ghi lại bộ đệm và `needsUpdate` khi có instance đổi bucket. Mesh bucket rỗng thì `visible = false`.
- Bounding sphere: một cầu cố định cho cả chunk (mọi instance, cả hai bucket), gán chung cho các mesh nên frustum culling đúng dù `count` đổi. Vải bay (`clothMaterial`) chỉ áp cho bản chi tiết.
- `count` / `tiles.get(key).count` vẫn là TỔNG instance (near + far), nên selftest/streamtest (`props` so với region.json và roofprops.json) không đổi. `stats()` = `{total, near, far, lodD, hyst}` để kiểm (chunk đang ẩn giữ số cũ).
- `removeTile` dispose mọi mesh của chunk (buffer dùng chung, dispose nhiều lần vẫn an toàn); hình học/vật liệu dùng chung không dispose.

## D31 vải bay trong gió (2026-12-23)
- Phần vật liệu tên chứa `cloth` của prop `laundry*` / `tarp*` được clone + `onBeforeCompile` (`clothMaterial`): quần áo phơi lắc quanh dây (đáy lắc mạnh nhất, đỉnh ở dây y = 1,9 đứng yên), bạt phồng xẹp ở sống (y = 0,55), góc buộc đứng yên. Pha theo vị trí instance, thời gian/gió dùng chung `windU` của treemat.js (trees.js cập nhật). Tắt: `?flutter=0` hoặc `?look=0`. Hình học prop chỉ có đỉnh ở góc nên cả mảnh vải lắc, không gợn giữa mảnh.

## Cập nhật: 2026-12-30 (draws, `?draws2=0` = cũ)
- `mergeProps`: các phần paint / iron / cloth của một loại -> một phần (batch.js `mergeInstParts`); vải laundry / tarp vẫn bay, cổng bằng `aPm.w`. 3 vật liệu dùng chung (thường, laundry, tarp) + một depth material.
- Ô stream (`addTile`): `_addGrouped` -> InstancedMesh chung theo nhóm 2x2 ô (`InstanceGroups`); `tiles.get(key)` = {entries, cx, cz, on, sh, gen, count}. `_tileUpdate` giữ nguyên quy tắc cũ từng ô: tầm `far`, bóng < 110 m, LOD có trễ. Đường v1 (`list`, `?stream=0`) vẫn theo chunk.
