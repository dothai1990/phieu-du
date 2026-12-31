# materials.js

Cập nhật: 2026-12-21

Kho vật liệu dùng chung cho tile (D18). File tile KHÔNG chứa ảnh; vật liệu đầy đủ (texture, M_atlas MASK) nằm 1 lần ở `materials.glb` (node `Mat_<tên>`).

## Bản đồ
- `loadLibrary(url, loader)`: đọc `materials.glb` → `lib` (tên → vật liệu có texture). Chưa vá, không vẽ.
- `shared(m, offset, sample)`: khóa = `tên|vertexColors|flatShading|side[|off]`. Lần đầu: bản sao của vật liệu kho với cờ của tile (`vertexColors`, `flatShading`, `side`), rồi `_patch` theo đúng thứ tự v1: `tameMaterial` → shader nhà (`patchBuildingMaterials`) → nền cỏ (`patchGroundMaterial`, nếu có texture nền) → đường (`patchRoads`). `offset` = lớp đất phủ (M_grass/M_pavement/M_asphalt): bản sao có polygonOffset cho mesh gộp. Bản của tile bị dispose (`_disposeDup`).
- `adopt(root)`: đổi vật liệu mọi mesh dưới root (dùng cho `features/water.glb`).
- `finishTile(root)`: `setupAO(root)` rồi điền `_ao`=1 cho mesh của vật liệu đã bọc AO mà thiếu thuộc tính (thiếu = 0 = tối đen).
- `addPrimers(parent)` / `hidePrimers()`: mỗi vật liệu đã thấy có 1 mesh mồi (cùng tập thuộc tính) để `compileAsync` + lần vẽ làm nóng biên dịch hết chương trình trước khi tile mới đến; `freeze()` rồi vật liệu lần đầu thấy sau đó vào `lateKeys` (cảnh báo console, selftest bắt).
- Vật liệu không có trong `materials.glb` → dùng nguyên bản đầu tiên thấy.

## Liên quan
assets.js (`tameMaterial`), buildingmat.js, groundmat.js, stream.js, main.js.

## Đường phố thật (D31, 2026-12-23)
- `_patch`: M_asphalt dùng `patchAsphaltMaterial` (groundmat.js) khi có bộ ground; không có thì vẫn `patchRoads` (buildingmat.js).

## Cập nhật: 2026-12-25 (main, light_1225): bọc ánh sáng nướng cho vật liệu nhóm
- `shared()`: sau `_patch(s)`, gọi `wrapAO(s)` trong 2 trường hợp:
  - bản clone ground-offset của M_asphalt / vỉa hè / cỏ (vật liệu mặt đất gộp trong batch.js);
  - vật liệu không offset có lưới mẫu mang `_ao` (nhóm Bldg_: M_wallwin_*, M_wallbay, M_broof...).
- Công tắc: `?gwrap=0` (hoặc `?bao=0`) tắt toàn bộ; `?bwrap=0` chỉ tắt phần nhà.
- Lý do: `setupAO(root)` chỉ duyệt root của ô, mà trong root chỉ còn bản va chạm đã xoá `_ao`/`_gi`. Vì vậy mặt đất và nhà trong bóng chỉ nhận ánh trời xanh, và app.gi / app.ao không tác dụng. Agent đã đo bằng `__pmWrap()`.
- Clone offset luôn đặt lại `aoWrapped: false` (dòng ~72), nên clone của một vật liệu đã bọc vẫn được bọc lại đúng.

- 2026-12-30: `_patch` gọi thêm `patchWallTex` (wallwear.js) cho `M_wallbay` / `M_wallwin_*` / `M_roofcl` / `M_roof_tin*` để hết lặp ảnh (chỉ khi `?wallx=1`, mặc định tắt).
