# trees.js

Cập nhật: 2026-12-19

Cây theo loài: đọc trees.json, thư viện `trees_models.glb` + `assets/trees/lib.json`; LOD0 mesh đầy đủ (đổ bóng, gió), LOD1 impostor 8 hướng; chọn LOD + cắt tầm nhìn trên CPU mỗi frame.

## Bản đồ
- parseTrees(); buildTrees() (cây tạm khi thiếu thư viện, chia ô 200 m)
- buildTreesFromModels(list, gltf, {renderer, shadows}) -> group (`userData.whenReady`, `userData.stats`)
- init(): tải lib.json + atlas + vỏ cây, bảng biến thể, buffer instance iA(x,y,z,k)/iB(yaw,fade,tint,seed), bakeAll(), `TreeController` (onBeforeRender của camera chính: cập nhật LOD + uTime; bỏ qua camera dưới mặt nước = pass phản chiếu)

## Liên quan
treemat.js (vật liệu), treeimp.js (bake), main.js (gọi + chờ whenReady, thay đổi 2 dòng), assets.js (nạp glb/json).

## Được dùng bởi
main.js, assets.js (parseTrees), treetest.js.

## Ghi chú
GTAO dùng depth chung (không pass pháp tuyến) nên không cần ẩn cây. Bake viewport phải đặt trên render target (renderer.setViewport bị nhân pixelRatio). URL: `tlod0`, `tfar`.

- 2026-12-18 (đợt hiệu năng): 3 mức LOD: LOD0 (< ~0,5·r0) / mid (đến r0, chỉ biến thể > 8k tam giác: si, xà cừ, phượng, bằng lăng v1) / impostor. Một luật mờ dần cho cả ba: `t` 0..2 ghi vào `iB.y`, LOD0 giữ điểm ảnh có noise <= 1-t, mid dùng `MID_DISCARD` (treemat.js), impostor giữ phần còn lại (dither bù nhau). `?tmid=` (0.5, tỉ lệ r0), `?tmidtris=` (8000; 1e9 = tắt mid), `?trefl=` (650 m, tầm cây trong phản chiếu).
- Phản chiếu hồ: `group.userData.reflection = {before(camera), after()}`; main.js đăng ký vào `lake.reflectionHooks`. `before` ẩn mọi mesh LOD0/mid/impostor thường, bật mesh `*_impRefl` (impostor, buffer riêng aR/bR, MỌI cây trong 650 m), `after` trả lại.
- Warm-up: `group.userData.warm(on)` bật mọi mesh với instanceCount 1 và tạm tắt controller (`st.warming`) để main.js vẽ thử 1 khung trước menu.

- 2026-12-18 (D22): `CFG.active.trees`: `lod0` x1,5 khoảng LOD0/mid, `far` x1,35 tầm vẽ, `translucency` (treemat `windU.uTrans`), `impostorShadow` (impostor đổ bóng bằng `impostorDepthMaterial`). Mỗi cây ghi `it.dm` (khoảng cách tới camera chính, 1e9 = không vẽ) để pass phản chiếu hồ (`water.trees`): giữ mesh LOD0/mid thật cho cây gần và chỉ vẽ impostor (buffer riêng) cho cây xa/ngoài khung hình. Thấp/Cao: mọi nhân số = 1, đường chạy giống cũ.

## W1b
Cập nhật: 2026-12-21
- D18 W1b: `buildTreesFromModels([], gltf, {stream:true})` rồi `userData.addTrees(key, parseTrees(json))` / `removeTrees(key)` / `treeCount(key?)` (sau `whenReady`). Buffer instance mỗi biến thể tăng gấp đôi (`regrow`, sức chứa đầu 8; `geometry.dispose()` trước khi gắn attribute mới → buffer instance cũ + VAO được xoá trên GPU, dữ liệu đỉnh dùng chung upload lại ở lần vẽ sau). Impostor bake 1 lần. Không có thư viện: `buildTreesFallbackStream()`. Cây của tile: tint/seed (và loài dự phòng khi thiếu `s`) lấy từ vị trí (`rnd01(0, x, z)`), không theo thứ tự trong file → cây giống nhau dù tile dựng lại; v1 vẫn theo chỉ số trong trees.json (khác v1 chút, yaw có sẵn trong json).

## Ghi chú 2026-12-22
- `BAND` (nửa dải dither LOD) 7 -> 2,5 m, `?tband=` chỉnh được: dải rộng làm cả tán bị đốm; dải hẹp chỉ thấy lúc chuyển LOD.

## 2026-12-22 (nhấp nháy)
- Thêm `userData.debugItems()` (trả mảng item, chỉ để công cụ đo). Nhấp nháy cây trong báo cáo do thứ tự buffer của composer (xem `stage.js.md`), KHÔNG do LOD/dither: camera đứng yên thì `d` cố định, dither theo `gl_FragCoord` nên ổn định. Chưa làm hysteresis LOD vì chưa có bằng chứng đảo LOD (dải 2,5 m vẫn liên tục theo khoảng cách).
- Còn nghi vấn chưa sửa: `ctl.onBeforeRender` ở pass AO (overrideMaterial) đặt `instanceCount=0` -> pass đổ bóng khung sau thấy 0 cây (cây có thể không đổ bóng khi AO bật). Đã viết `web/tools/treestate.js` để kiểm tra.

**Cập nhật: 2026-12-24**: sửa cây không đổ bóng khi bật AO (Cao/Tối đa): lượt GTAO (scene.overrideMaterial) vẫn tạm đặt instanceCount = 0, nhưng nay lưu số cũ vào `aoSaved` và trả lại trong `scene.onAfterRender` (bọc hàm cũ, cài một lần, cờ `scene.__treeAOHook`). Trước đó số 0 còn nguyên tới khung sau, mà bản đồ bóng được vẽ trước khi controller chạy → bóng không có cây. Ảnh kiểm: web/_shots/treeshadow/ (data/work/treeshadow/run.sh).

## 2026-12-24 (đo bóng cây)
- `?treeshadowdbg=1`: đếm lượt vẽ cây trong pass bóng (`window.__treeShadowDbg`: passes, draws, inst, byMat, last); `?treeshadowdbg=off`: cây không đổ bóng (so A/B). Script: data/work/treeshadow2/dbg.sh -> web/_shots/treeshadow2/.
- Kết quả đo Cao (góc 15 m): cây CÓ được vẽ vào bản đồ bóng (bark/leaf depth ~2230 lượt mỗi loại, instanceCount > 0, không lượt nào = 0) -> lỗi "không thấy bóng" không nằm ở instanceCount/customDepthMaterial.

## 2026-12-24 (cây thật)
- `init()`: nạp `lib.atlasN` (atlas pháp tuyến lá) CHỈ khi `wantedQuality()` là high/max lúc vào game → Thấp không tải thêm. Đổi chất lượng giữa chừng không nạp lại (Thấp→Cao: lá không có normal map tới lần tải sau).
- Atlas lá nay là `.webp` (lib.json `atlas`/`atlasN`); TextureLoader dùng ảnh trình duyệt nên đọc WebP như PNG.

## Cây nhìn gần (2026-12-25)
- `?treelib=<thư mục so với trang>`: nạp lib.json, trees_models.glb (GLTFLoader riêng) và texture từ bản staging (chỉ để thử).
- `lib.atlasHi` (atlas lá 4096) được nạp ở Cao/Tối đa nếu có (aniso 8); `?tatlas=lo` = luôn dùng 2048. Thư viện hiện tại chưa có atlasHi -> không đổi gì.

## 2026-12-28 bóng cây lốm đốm (WEB NHANH vòng 2)
- `dappleDepth(m)` (trước `buildTreesFromModels`): chèn vào pass bóng của LÁ (`leaf.depth`, `leafMid.depth`) đoạn `discard` khi nhiễu 2 tầng (theo texel shadow map) < DAPPLE. PCF làm mềm lỗ thành đốm sáng. Chỉ lá, không đụng thân/cành (bóng thân giữ nguyên).
- `?dap=<0..0.6>`: tỉ lệ lỗ, mặc định 0.36; `?dap=0` = tắt (cũ). Khoá cache chương trình có `Dap<giá trị>`.
- Giới hạn: mảng bóng đen lớn trên đất (cành/thân + tán dày ở LOD khác) vẫn còn một phần; CSM của maxfx.js chưa đụng.

## 2026-12-29 bóng cây bớt đen (review_1229 phố #4)
- `DAPPLE` mặc định 0.36 -> 0.44 (khoảng 1/3 texel hở thay vì 1/5). `?shfix=0` = 0.36; `?dap=<t>` vẫn thắng. Cùng công tắc `?shfix=0` trả luôn `shadow.intensity` 0.85 + hemi 0.12 trong stage.js. Phần lá alpha-test của pass bóng có từ trước (leafMaterial depth), chỉ đổi mật độ lỗ.

