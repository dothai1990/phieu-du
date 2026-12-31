# maxfx.js

Cập nhật: 2026-12-31

Phần thêm của mức "Tối đa" (SPEC D22): tia sáng, độ sâu trường ảnh, bóng đổ nhiều tầng, độ nét texture. Chỉ được tạo khi chất lượng = max (stage.js tạo `CascadedSun` ngay nhưng nó rỗng cho tới khi `enable`); mọi số lấy từ `CFG.quality.max` (config.js).

## Bản đồ
- `GodRaysPass(depthTexture, opts)`: pass hậu kỳ. Vẽ vào target riêng (nửa độ phân giải, `godrays.scale`): với mỗi điểm ảnh lấy `samples` mẫu dọc tia hướng về mặt trời trên màn hình, chỉ cộng các điểm là trời (depth >= 0.99999) và sáng hơn `threshold` (kẹp `clamp`), giảm dần theo `decay`; sau đó cộng vào ảnh với màu ấm. Cây/nhà che trời nên chừa lại các vệt sáng giữa tán. Đọc depth chỉ khi đang vẽ vào target riêng (không đọc depth của target đang gắn framebuffer, tránh lỗi feedback loop). `setSun(uv, k)` do stage đặt mỗi khung: k = mức camera quay về phía nắng; k nhỏ thì pass chỉ chép ảnh
- `DofPass(depthTexture, camera, opts)`: độ sâu trường ảnh, mặc định TẮT (`dof.on`, hoặc `?dof=1`). 16 mẫu xoắn ốc, bán kính mờ theo khoảng cách tới mặt phẳng nét (`focus`, `range` mét, `strength` px tối đa)
- `CascadedSun`: bọc `three/addons/csm/CSM.js` (vendor 0.187.0). `enable(csm, shadowSize)` tạo CSM (3 đèn, mỗi đèn 1 bản đồ bóng), `setupMaterials()` gọi `csm.setupMaterial` cho mọi vật liệu của mesh có `receiveShadow` (bỏ ShaderMaterial; addon ghi đè `onBeforeCompile` nên ở đây nối chuỗi: hàm cũ chạy trước, CSM sau), `update()` mỗi khung, `frustums()` khi đổi near/tỉ lệ khung, `disable()` trả hết về như cũ. CSM thay `ShaderChunk.lights_fragment_begin` toàn cục lúc khởi tạo nhưng nhánh không có `USE_CSM` giữ nguyên mã gốc
- `CSM_NEAR` (2026-12-23, "nhìn gần"): 4 tầng chia theo phần của `maxFar` [0,02 0,075 0,28 1] = 28 / 105 / 392 / 1400 m (cũ: 3 tầng 'practical' lambda 0,5, tầng đầu ~235 m nên bóng gần mờ), bán kính PCF mỗi tầng [1 1,8 2,8 3,8] texel (gần sắc, xa mềm: thay PCSS, vì bộ lấy mẫu so sánh phần cứng của three không đọc được độ sâu vật chắn), bias theo MÉT mỗi tầng `biasM` + `normalBiasM`. `frustums()` đặt `shadow.camera.far` mỗi tầng = margin + đường kính tầng + 20 và đổi bias mét -> đơn vị depth. Lỗi cũ: addon dùng chung lightFar 2000 m nên bias -0,0002 = lệch 0,4 m theo tia nắng (bóng hở khỏi bó vỉa/đồ vật, peter-panning). `?csmx=0` = như cũ. `c.near` (nếu config có) đè `CSM_NEAR`
- `setAnisotropy(scene, level)`: đặt anisotropy cho mọi texture trong vật liệu của cảnh (nhớ giá trị gốc để trả lại; `needsUpdate` vì thông số lấy mẫu chỉ áp lúc tải lên GPU)

## Liên quan
- config.js: `CFG.quality.max.{csm,godrays,dof,anisotropy}` (`csm.cascades`/`mode` bị `CSM_NEAR` thay khi không có `?csmx=0`)
- nearfx.js / contactshadow.js / taa.js: phần còn lại của vòng "nhìn gần" (bóng tiếp xúc, TAA)
- stage.js: tạo và gọi các lớp này (`_buildComposer`, `setQuality`, `render`)
- vendor: three/examples/jsm/csm/{CSM,CSMFrustum,CSMShader}.js (thêm 2026-12-18, xem vendor/VERSIONS.md), postprocessing/Pass.js

## Được dùng bởi
- stage.js

## Ghi chú
- Pass tia sáng/DOF nằm TRƯỚC bloom và OutputPass nên làm việc trong không gian HDR tuyến tính.
- Đo trên iGPU Intel: xem web/README.md mục "Mức Tối đa".

## Cập nhật 2026-12-24 (trời/hồ)
- 2026-12-24 GodRaysPass.tint lấy từ CFG.sunColor (thành phần hiển thị, 0xffe2bc → 1, 0.89, 0.74); trước cố định (1, 0.86, 0.62) cho nắng 18°.

## 2026-12-31 maxperf
- `CascadedSun._cadence()` (sau `csm.update()`): tầng i vẽ lại mỗi `csm.every[i]` khung (pha `CAD_PHASE` [0,1,0,3]: tầng 1 khung lẻ, 2 khung chẵn, 3 khi f%4==1), dùng `shadow.autoUpdate=false` + `needsUpdate` của three. Tầng bỏ qua giữ bản đồ VÀ ma trận cũ (three chỉ cập nhật `shadow.matrix` khi vẽ) → bóng neo vào thế giới, không trôi; chỉ vật động trễ. Vẽ ngay khi tâm hộp CSM muốn đã lệch > `CAD_DRIFT` (3 %) bề rộng hộp so với lúc vẽ, hoặc hướng nắng đổi. `?csmcad=0` → `every=null` → mọi tầng mỗi khung.
- Cỡ bản đồ riêng mỗi tầng (`csm.sizes`, tầng gần 2048): `enable()` đặt `mapSize`, `_snap()` bắt lại tâm tầng đó theo lưới texel của chính nó (CSM.update bắt theo `shadowMapSize` chung). `?csmsz=0` = cũ.
- `GodRaysPass` lấy `samples` từ config lúc tạo (24, `?grq=0` = 40).
