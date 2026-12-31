# stage.js

Cập nhật: 2026-12-31

Renderer, trời, nắng, sương mù, chuỗi hậu kỳ (AO, bloom, chỉnh màu, khử răng cưa), đổi chất lượng, bóng đổ bám người chơi, near thích ứng.

## Bản đồ
- sunDirection(): hướng nắng từ `CFG.sunAzimuthDeg/ElevationDeg` (la bàn, bắc = -Z)
- patchFog(): sửa `THREE.ShaderChunk.fog_*` một lần (trước khi vật liệu nào biên dịch): sương mù ngả màu ấm về phía mặt trời (`CFG.fogSunColor`, `fogSunPower`), hằng số nhúng thẳng vào shader, không có uniform
- Stage constructor: renderer `antialias:false` (AA do chuỗi hậu kỳ lo), ACES (`CFG.toneMapping`, đổi bằng `?tm=agx|neutral`), `PCFShadowMap` + `shadow.radius` 2.5 (PCFSoft đã bị three bỏ), Sky procedural + PMREM làm ánh sáng dự phòng, nắng, đèn bán cầu nhẹ
- `?cfg=khoá:giá_trị,...` ghi đè số trong CFG (một cấp: `grade.warm:0.5`), `?exp=`, `?tm=`, `?post=0` (bỏ composer), `?ao=0|1` — chỉ để chỉnh/so sánh
- _buildComposer(): `EffectComposer` dùng 1 render target half-float có depth texture. Chuỗi: RenderPass -> GTAOPass (đọc depth của RenderPass, `setGBuffer(depth)`: không vẽ cảnh lần 2; pháp tuyến tái dựng từ depth) -> UnrealBloomPass (chỉ Cao) -> OutputPass (tone map + sRGB, đã sửa shader thêm chỉnh màu: ấm ở vùng sáng, bão hòa, vignette, nhiễu 1/255 chống sọc trời) -> FXAAPass (Thấp) hoặc SMAAPass (Cao)
- GTAOPass: `_overrideVisibility` được bọc để ẩn `stage.grassRoot` (nhóm cỏ instancing) khỏi lần vẽ pháp tuyến AO (MeshNormalMaterial không hiểu instancing, sẽ vẽ rác ở gốc toạ độ + vẽ gấp đôi)
- loadEnvironment(url): async, nạp EXR 2K -> `scene.background` (HDR gốc, có mặt trời), `scene.environment` = PMREM của bản đã cắt mặt trời (nửa float bị kẹp ở 10.0, tránh nắng bị tính hai lần), xoay quanh Y cho mặt trời HDRI (+X) trùng hướng nắng; ẩn Sky. Lỗi thì giữ Sky procedural
- setQuality(q): DPR, kích thước bóng, bật/tắt AO/bloom/FXAA/SMAA theo `CFG.quality[q]`; AO nửa độ phân giải ở Thấp (`ao.scale` 0.5, gọi `gtao.setSize` sau `composer.setSize`)
- resize(), updateShadow(center, altitude) (hộp bóng nửa cạnh = `CFG.shadowNear` + 0.9 x độ cao, tối đa 150), adaptNear(camY, arm), render() (composer hoặc renderer)

## Liên quan
- config.js (mọi số chỉnh); vendor three: Sky.js, postprocessing/*, shaders/*, loaders/EXRLoader.js
- assets/env/DaySkyHDRI063B_2K.exr (nguồn + giấy phép: vendor/VERSIONS.md)
- main.js: gọi `stage.loadEnvironment` song song với `loadAssets`, và `stage.adaptNear`
- water.js: Water.js tự vẽ phản chiếu bằng `renderer.render` lồng bên trong RenderPass; target hiện tại được Water khôi phục nên chạy bình thường trong composer; phản chiếu nằm ở không gian tuyến tính (tone map chỉ ở OutputPass)

## Được dùng bởi
- main.js, water.js (sunDir, envTexture), selftest.js

## Ghi chú
- Sương mù: `fogColor` = màu chân trời HDRI phía ngược nắng x `skyBackgroundIntensity` (đo bằng đọc điểm ảnh EXR); `fogSunColor` ấm khi nhìn về phía nắng. Đổi HDRI thì đo lại hai màu này.
- AgX so với ACES (2026-12-18): AgX phẳng và nhạt màu, ACES đậm và ấm hơn -> chọn ACES.

- 2026-12-18 (đợt hiệu năng): AO theo cấu hình `ao.{scale,samples}` (Thấp 0,5/8, Cao 0,6/8; trước Cao là 1,0/12+12 ≈ 20 ms): `updateGtaoMaterial/updatePdMaterial({samples})` trong setQuality. DPR thích ứng: `adaptDpr(ms, now)` gọi mỗi khung khi đang chơi; các mức [DPR chất lượng, 1, 0.85]; hạ 1 mức khi trung bình > 33 ms trong 2 s (khóa tăng lại 15 s x số lần hạ), tăng 1 mức khi < 22 ms liên tục 3 chu kỳ 2 s. Tắt bằng `?adapt=0` hoặc `?dpr=`.

- 2026-12-18 (D22 mức Tối đa): `CFG.active` = cấu hình chất lượng đang dùng (trees.js/water.js đọc). setQuality(max): bật CSM (`CascadedSun`, đèn nắng đơn tắt `visible=false`, `updateShadow` bỏ qua), GTAO đủ độ phân giải 16 mẫu + `radius/intensity` riêng (bóng tiếp xúc), `GodRaysPass` + `DofPass` (tạo sẵn, tắt ở Thấp/Cao), bloom `bloomStrength`, anisotropy 16 (`setAnisotropy`), sương mù theo độ cao (patchFog: `fogDensity` ÂM = bật; Thấp/Cao giữ dương nên sương như cũ; độ dày tia sương lấy trung bình giải tích theo độ cao camera -> mảnh), `loadEnvironment(url, hi)` thử `DaySkyHDRI063B_4K.exr` rồi lùi về 2K; `_syncHires` nạp lại HDRI + bộ nền 2K khi người chơi đổi mức trong menu. Cờ URL: `?csm=0`, `?godrays=0`, `?dof=1`, `?hfog=0`. TAA không làm (TAA của three chỉ tích lũy khi đứng yên, bóng ma khi bay) -> SMAA.

- 2026-12-19 (sửa màn đen khi đổi DPR): `resize()` giữ cỡ composer là SỐ NGUYÊN (`composer.setPixelRatio(1)` + `setSize(floor(w*pr), floor(h*pr))`; `_applyDpr`/`setQuality` không gọi `composer.setPixelRatio(dpr)` nữa) và đặt cỡ depth texture của rt1/rt2 ngay + `dispose()`: GTAO/godrays/DOF đọc `renderTarget2.depthTexture` trước khi three gắn lại RT, nếu không texture cấp phát theo cỡ cũ -> framebuffer lệch cỡ. Chẩn đoán: bọc `renderer.setRenderTarget` + `gl.checkFramebufferStatus` (36057 = lệch).

- (2026-12-19, D27) `setEdgeFog(k)`: nhân mật độ sương `_fogBase*(1+k*CFG.bounds.fogBoost)` (chỉ uniform, không biên dịch lại); `setQuality` lưu `_fogBase` và giữ k hiện tại.

## Cập nhật 2026-12-22
- `loadEnvironment`: sau khi tạo bản probe (cắt 10), cắt tiếp chính texel nền ở `CFG.skySunClip` (đĩa mặt trời HDRI quá sáng làm bloom / tia sáng phủ trắng khung hình).

## Sửa nhấp nháy toàn màn hình 2026-12-22
- `render()`: sau `composer.render()` nếu `readBuffer !== renderTarget2` thì `swapBuffers()` (tắt bằng `?parity=0` để so A/B). Lý do: GTAO / godrays / DOF chỉ đọc depth của `renderTarget2`; AO + output + AA = 3 pass đổi buffer (số lẻ) nên cảnh cứ khung chẵn vào rt2, khung lẻ vào rt1 và AO lật mỗi khung (nhà + cây nhấp nháy ~10-12 % điểm ảnh khi camera đứng yên, lag-2 chỉ 0,3 %). Đo bằng `web/tools/flick.js`.

## D31 camera và màu (2026-12-23)
- `this.look` (`?look=0` tắt toàn bộ, để so A/B; ghi ra `CFG.lookOn` cho water.js/props.js). Gọi `patchCloudShadows` (look.js) ngay sau `patchFog`.
- Chỉnh màu trong OutputPass thêm `uLift` (điểm đen), `uContrast` (đường S nhẹ), `uWB` (cân trắng ấm), `uGreen` (kéo xanh lá chói về olive). Giá trị: `CFG.look.grade` gộp với `cfg.grade` của mức; áp cho mọi mức (không tốn).
- `ExposurePass` (look.js) đặt trước OutputPass, bật khi mức có `autoExposure` và không có `?exp=`/`?ae=0`; phơi sáng gốc `CFG.look.exposure` (look=0: `CFG.exposure`).
- Bloom: `cfg.bloomThreshold` (Cao 3,2 / Tối đa 2,6; cũ 6) → tường nắng sáng nhất hơi lóe.
- Sương theo độ cao nay bật cả ở Cao (`quality.high.hfog`), hằng số chunk vẫn lấy từ `quality.max.hfog`.
- `render()` tính dt và gọi `updateClouds` (mây trôi; tắt bằng `?clouds=0`).

## Nhìn gần không giả (2026-12-23)
- `_buildComposer` gọi `installNearFx(this)` (nearfx.js) sau FXAA/SMAA: chèn bóng tiếp xúc sau GTAO và TAA trước bloom, theo `onQuality`; TAA bật thì tắt FXAA/SMAA; bọc `composer.render` để lệch camera mỗi khung. Câu "TAA không làm" ở mục 2026-12-18 đã cũ: TAA mới tự chiếu ngược nên bay không ra bóng ma. Cờ `?cs=0`, `?taa=0`, `?nearfx=0`; `?csmx=0` (maxfx.js) = tầng bóng cũ.

## Cập nhật 2026-12-24 (trời/hồ)
- 2026-12-24 `patchSky(sat, tint)`: sửa ShaderLib.backgroundCube (nền trời) thêm bão hòa + tông xanh, hằng số nướng một lần từ CFG.skySaturation/skyTint; `?skyfix=0` = trời cũ (2.6, không patch). Lý do: trời 067B x 2.6 qua ACES + wb>1 bị cắt trắng hồng.
- 2026-12-24 (light_1224 vòng 2): `patchSky(sat, tint, fade)` — độ bão hòa trời giảm dần theo sắc độ texel ((max-min)/max, tuyến tính) trong khoảng `CFG.skySatFade` [0,3; 0,6]: chân trời nhạt được tăng đủ, vùng xanh đậm xa mặt trời giữ nguyên (×1,35 phẳng làm lakeN xanh đậm giả, b/r 2,09).
- 2026-12-25 `patchSky(sat, tint, fade, haze, sunDir)`: thêm lớp mù (CFG.skyHaze) — trộn màu trời (tuyến tính, sau intensity, trước skyTint) về một màu xám xanh, `amount` ở chân trời, hết ở `top` độ, x(1+`anti`) ở nửa ngược nắng (dùng vWorldDirection + sunDir nướng hằng). `?haze=0` = tắt. Lý do: chân trời game cháy 240–253 còn ảnh thật 200–235, xa nắng xanh đậm b/r 2,1 — một màu đích kéo cả hai về ảnh.

## 2026-12-25 light_1225 (CHƯA kiểm bằng ảnh)
- `patchSky(sat, tint, fade, haze, sunDir, knee)`: thêm khối `skyKnee` ngay sau `backgroundIntensity` (trước bão hòa / lớp mù): L > knee nén `knee + (cap-knee)(1-exp(-(L-knee)/(cap-knee)))`, nhân rgb theo L'/L, trừ đĩa mặt trời. Lý do: vầng sáng 4–30° quanh nắng có L 1,2–3 (x1.8) → ACES + grade thành trắng phẳng (đo `web/_shots/light_1225/skysun.mjs`). `?knee=0` = tắt.
- `this.exposure.camera = this.camera` để ExposurePass biết hướng nhìn (đo sáng bỏ trời).

## 2026-12-28 bóng mềm hơn (WEB NHANH vòng 2)
- `sun.shadow.intensity = CFG.shadowIntensity` (0.85: bóng chừa 15 % nắng, hết đen mực) và `shadow.radius = CFG.shadowRadius` (3.5, cũ 2.5). `?shi=1` / `?shr=2.5` = cũ. maxfx.js (CSM) không đổi.
- Cùng đợt: config.js đổi sáng phố (exposure 1.3, sun 4.1, env 1.43, auto exposure mới). Xem config.js.md.

## 2026-12-29 rìa vùng, trời, bóng (review_1229)
- `edgeU` (uniform dùng chung kiểu `cloudU`, khai báo `uniform vec4 edgeP` trong fog_pars_fragment): tâm + nửa cạnh hình chữ nhật dữ liệu. Đoạn fog_fragment thêm: `fogFactor = max(fogFactor, strength * smoothstep(-width, 40, khoảng cách điểm ảnh tới rìa) * smoothstep(30, 150, fogD))` -> sương đặc dần từ 30 m trong rìa tới 40 m ngoài rìa, nhưng vật gần camera (< 30 m) vẫn rõ. Tính theo vị trí điểm ảnh (cameraPosition + vFogDir), nên photomatch (tắt `setEdgeFog`) vẫn thấy.
- `Stage.setRegionEdge({x0,x1,z0,z1})` (gọi ở main.js sau `player.setBounds`, dùng `clip` = bbox vùng): nạp `edgeU` + dựng "váy": 3 hình chữ nhật đồng tâm ở y = -0.06 (chui dưới đất 3 m; đặc màu sương tới rìa + 120 m; trong dần tới rìa + 900 m để trời mù hiện qua, không còn đường cắt ngang chân trời). Trong suốt, không ghi depth, 16 tam giác. `?edge=0` = không patch, không váy (cũ).
- `?skyhz=0` = `CFG.skyHazeOld`; `?shfix=0` = shadow.intensity 0.85 + hemi 0.12 (mặc định mới đọc CFG 0.75 / 0.2).

## 2026-12-30 hiệu năng + chân trời (perfweb)
- `frameNo`; `cfg.shadowEvery` (Thấp/Cao 2): bản đồ bóng vẽ ở khung lẻ (xen với gương hồ); bản đồ cũ giữ ma trận cũ nên chỉ vật động trễ 1 khung. `?shcad=1` = cũ.
- `updateShadow` (`CFG.shadowFit`, `?shfit=0` = cũ): bay cao thì hộp bóng đẩy theo hướng nhìn, cỡ theo bậc 8 m (tối đa 210), PCF radius giảm theo cỡ, normalBias tăng theo cỡ.
- `patchSky(..., horizon)` (`CFG.skyHorizon`, `?hz=0`): trời ở chân trời lấy đúng màu sương (`fogColor`, ngả `fogSunColor` về phía nắng) → hết vạch cứng đất/trời.

## 2026-12-31 maxperf
- `GpuFrameTimer` (đầu file): GPU ms cả khung bằng EXT_disjoint_timer_query_webgl2, chỉ chạy khi dynres bật (`render()` bọc `composer.render`); prof.js tạm dừng nó và tự điền `ms`.
- `_wantPr()`: pixel ratio = min(DPR, mức) × trần `cfg.maxPixels` (sqrt(maxPixels / số px cửa sổ)) × `_dynS`. `_applyDpr()` và `resize()` dùng nó (trần đi theo cỡ cửa sổ).
- Dynres (`cfg.dynres`, chỉ Tối đa; `?dynres=0`, `?adapt=0`, `?dpr=` tắt): `adaptDpr` chuyển sang `_dynStep` — mỗi ~1 s lấy L = GPU ms (nếu có timer) hoặc khoảng khung; L > down → giảm 1 bậc (2 bậc khi > target×1,35; không giảm khi GPU rảnh < 70 % khung = nghẽn CPU); L < up (GPU) 2 cửa sổ / khoảng khung < target+0,9 trong 4 cửa sổ → tăng 1 bậc. Không có timer thì tăng là "thử": thử xong tụt ngay → khoá tăng 8 s, gấp đôi tới 60 s. Bỏ 400 ms sau mỗi lần đổi cỡ. `dynInfo` = {fi, gpu, s}. `_dynReset()` trong `setQuality`.
