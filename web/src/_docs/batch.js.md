# batch.js — gộp mesh tile theo nhóm 2x2 (D18 hiệu năng)
Cập nhật: 2026-12-23
- `TileBatcher(parent, {span})`: các tile cùng nhóm `floor(tx/span), floor(tz/span)` (mặc định 2 = 400 m) dùng CHUNG một mesh gộp cho mỗi (lớp Bldg/Ground, vật liệu, bố cục thuộc tính). Giảm lượt vẽ chính/bóng so với mỗi tile một mesh (v1 gộp 300 m).
- Buffer có DUNG LƯỢNG dư (x1,35): `add(tl, material, geometry, {cls, name})` chép hình học tile vào chỗ trống ở đuôi và chỉ tải dải đó lên GPU (`addUpdateRange`, `setDrawRange(0, icount)`); `geometry` bị dùng hết. Hết chỗ mới `_grow` (buffer mới, chép lại cả nhóm, tải lại toàn bộ — hiếm). Index luôn Uint32 nếu dung lượng đỉnh > 65535.
- Mỗi mesh giữ `parts` {key, v0, vn, i0, inn, sphere, box} = chỗ của từng tile; bounding sphere/box của nhóm = hợp các phần (đặt tay, không để three tính trên cả vùng dư).
- `removeTile(key)` -> `{dead, alive}`: mesh hết tile (đã dispose) / mesh còn lại sau khi dồn các phần phía sau xuống (`copyWithin`, trừ offset đỉnh trong index; chỉ tải lại đuôi bị dịch). `stats` {grows, appends, shifts}. Tên mesh giữ tiền tố `BldgTile_`/`GroundTile_`.
- Lý do viết lại (2026-12-21): bản đầu dựng buffer MỚI cho cả nhóm mỗi lần tile vào/ra (chép + tải lại vài MB, lát attach 25–50 ms, bài `w1b-no-hitch-crossing-tiles` rớt 100–133 ms); giờ mỗi lần vào/ra chỉ chạm một dải.
- Dùng bởi: stream.js (`_attachGen`, `unload`), main.js (`mirrorRule` cho danh sách ẩn khỏi gương hồ, đọc `boundingSphere`). Liên kết: assets.js `mergeTileSteps(..., sink)`, config.js `CFG.stream.batch`, URL `?batch=N`.

## Sửa khựng khi gắn tile (Cập nhật: 2026-12-23)
- `*attachSteps(tl, root, getMat)` (generator, stream.js gọi thay `assets.mergeTileSteps` + `add`): gom mesh ô theo (lớp, vật liệu, bố cục thuộc tính), mỗi nhóm `_reserve` chỗ trong buffer nhóm 2x2 rồi `_writeSteps` chép TỪNG mesh ô vào đúng chỗ (tối đa `VSTEP` = 32768 đỉnh / 98304 chỉ số mỗi bước; nhân ma trận nếu mesh không ở gốc; hộp bao tính luôn khi chép), `_commit` = đặt dải tải lên GPU + bounds + hiện mesh. Không còn `mergeGeometries` theo tile (khối 10–90 ms mỗi vật liệu) và bớt một lần chép.
- Trong lúc chép, chỉ số của phần đang dở = 0 (tam giác suy biến, không hiện); đuôi cũ (phần đã dồn ra) được ghi 0 khi giữ chỗ. Mesh nhóm mới tạo ẩn tới lần commit đầu.
- `_growSteps`: hết chỗ thì cấp buffer mới (lần đầu x2,2 vì nhóm chứa tới 4 tile, sau đó x1,5), chép phần cũ theo khúc `CHUNK` (524288 phần tử) mỗi bước, mesh cũ vẫn vẽ tới lúc đổi. stream.js hoãn gỡ tile khi đang có job attach nên không phần nào bị dồn giữa chừng.
- `add()` / `_grow` cũ giữ cho đường so sánh `?attach=v0`.
- Kết quả đo: xem web/README.md "Sửa khựng khi vào ô mới".

**Cập nhật: 2026-12-23 (sửa theo Opus review)**: `_reserve` nay tải luôn vùng chỉ số đã xóa về 0 lên GPU (trước chỉ sửa bản CPU → sau khi gỡ 1 tile, khung giữa reserve và commit vẽ tam giác rác).

**Cập nhật: 2026-12-23**: `COL_DROP` bỏ thêm `_gi` (ánh sáng nướng D31) khỏi bản va chạm.

## Cập nhật: 2026-12-25 (main, light_1225): bù `_ao`/`_gi` cho lưới nhóm
- `attachSteps`: mesh `Ground_*` (không phải collisionOnly) thiếu `_ao`/`_gi` được gán `_ao` = 1, `_gi` = 0 TRƯỚC khi tính khoá nhóm, nên layout trong cùng nhóm giống nhau.
- Nhóm không phải Ground dùng vật liệu đã bọc (`userData.aoWrapped`) cũng được bù 2 thuộc tính này cho từng mesh.
- Lý do: vật liệu đã bọc mà lưới thiếu thuộc tính thì đọc ra 0 và bị tối.

## Cập nhật: 2026-12-30 (draws): giảm lượt vẽ (`?draws2=0` = đường cũ)
- `attachSteps`: `Ground_Base_<tx>_<tz>` (mỗi ô một lượt vẽ) gộp vào nhóm 2x2 như ô Ground, KHÔNG polygon offset (khoá nhóm riêng `base|`, tên mesh `GroundTile_..._base_...` nên gương hồ vẫn ẩn); bản va chạm giữ như ô.
- `_mergeDetailSteps`: các `Detail_*_NoCol` của MỘT ô (3-4 mesh, cùng M_atlas) -> một mesh `Detail_<tile>_m<n>_NoCol`, vẫn là con của `tl.root` nên `_cullDetail` (stream.js), luật gương (main.js) và dispose không đổi. Gộp theo ô chứ không theo nhóm vì `_cullDetail` ẩn theo từng ô.
- `mergeInstParts(parts, tag)` + `instMaterial` / `instDepthMaterial`: gộp các phần vật liệu của một mẫu thành một hình học, `aPm` = (roughness, metalness, mặt đơn, tag). Mặt đơn: bỏ mặt sau ở lượt chính, bỏ mặt trước ở lượt bóng (giống FrontSide cũ).
- `InstanceGroups(root, kinds, {farShadow, pad})`: mỗi (loại, near/far) một InstancedMesh cho nhóm `?pspan=` (2) x 2 ô. Ô vẫn tự quyết instance nào vẽ (`on`, `st`) và đổ bóng (`sh`): instance của ô đổ bóng được ghi trước, `onBeforeShadow` hạ `count` về `userData.nsh`. Chỉ frustum culling là theo nhóm. Đổi tập ô thì dựng lại mesh của nhóm (`_build`); chủ gọi `touch(key)` rồi `flush()`.
- Dùng bởi: props.js, bikes.js (`DRAWS2`, `InstanceGroups`, `mergeInstParts`, `instMaterial`).
