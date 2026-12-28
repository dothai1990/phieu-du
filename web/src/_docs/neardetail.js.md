# neardetail.js

Cập nhật: 2026-12-19

Hình 3D thật gần camera (ban công, chuồng cọp, mái che, tầng cơi nới, phòng trên mái) từ `near_detail.glb`: mesh `Near_<ix>_<iz>_NoCol` mỗi ô 100 m. Chỉ vẽ ô có tâm trong tầm (có độ trễ), không bao giờ vào va chạm / gương hồ.

## Bản đồ
- `NearDetail(gltf)`: `prepareStatic` (đổ bóng cho `Near_*`), gom ô theo tên (tâm ô = ((ix+0.5)*100, (iz+0.5)*100) mét cảnh), tất cả ẩn lúc đầu.
- `setQuality(q)`: tầm hiện/ẩn (m): thấp 90/112, cao 130/155 (bóng 60 m), tối đa 200/230.
- `update(camera)`: mỗi khung, khoảng cách ngang tới tâm ô; hiện khi < hiện, ẩn khi > ẩn. `shown` = số ô đang vẽ.
- `warm(on)`: hiện hết một lần lúc warm-up để biên dịch chương trình.

## Liên quan
- buildingmat.js: `setNearDetail(true)` làm mờ ban công/chuồng cọp vẽ phẳng trong ~85–120 m.
- main.js: tạo, thêm vào `stage.scene` (không phải `scenery`), `lake.reflectionHide`, `update` mỗi khung.
- pipeline: `near_detail.glb` (agent pipeline), manifest vai trò `nearDetail`.

## Được dùng bởi
- main.js

## Ghi chú
Thiếu file thì không có gì thay đổi (không lỗi). `?near=0` tắt.

## 2026-12-18 nối dữ liệu thật
Cập nhật: 2026-12-18
- Có `grid` = [ix0, iz0, nx, nz] và `tex` (DataTexture R8, 255 = ô đang vẽ); `update` ghi vào đó khi ô bật/tắt. main.js: `setNearDetail(true, near.tex, near.grid)`. buildingmat.js tra texture để tắt đồ vẽ phẳng đúng ô.
- Bóng: chỉ ô cách camera < 55 / 75 / 110 m (thấp/cao/tối đa, tính tới hình vuông ô) mới `castShadow` (pass bóng là phần tốn nhất của 1,2 triệu tam giác).

## 2026-12-19
Cập nhật: 2026-12-19
- near_detail.glb mới không có NORMAL (flat): GLTFLoader tạo vật liệu `flatShading=true` kèm `vertexColors`; atlas gắn qua facadeatlas.js. Đã kiểm ảnh Cao: bóng/chớp/ban công đúng.

## W1b
Cập nhật: 2026-12-21
- D18 W1b: `new NearDetail(null, {cellRange})` + `addTile(key, gltf, prep)` / `removeTile(key)` (dispose hình học, ô gỡ ghi 0 vào lưới R8). Lưới cấp 1 lần theo `region.cellRange` (inclusive), `grid` = (ix0, iz0, nx, nz). `prep(root)` = main.js: `store.adopt` + `useAtlasOnNear` (gắn atlas 1 lần mỗi vật liệu). Gốc tile tên `NearTile_<key>` (không trùng `Near_*`). v1 `new NearDetail(gltf)` không đổi.
