# config.js

Cập nhật: 2026-12-31

Hằng số dùng chung: độ cao tối đa, tốc độ bay/đi, camera (near/far, `camNearMax`), chất lượng Thấp/Cao, hướng nắng, điểm xuất phát, danh sách ghi công mặc định.

## Bản đồ
- CFG: `quality.high` = DPR 1.25, bóng 2048, phản chiếu, `waterRes` 512, AO đủ độ phân giải, bloom, SMAA; `quality.low` = DPR 1, bóng 1024, AO nửa độ phân giải, FXAA
- Ánh sáng/ảnh (2026-12-18, SPEC D14): `sunColor/sunIntensity`, `exposure`, `toneMapping` (4 = ACES), `envIntensity` (ánh sáng HDRI), `hemiIntensity`, `skyBackgroundIntensity`, `hdri` (đường dẫn dưới assets/), `hdriYawOffset`, `fogColor/fogSunColor/fogSunPower/fogDensity`, `shadowNear`, `ao`, `bloom`, `grade` (vignette, warm, saturation)
- `sunElevationDeg` 18 khớp mặt trời trong HDRI; đổi HDRI thì đo lại độ cao mặt trời và màu sương mù
- DEFAULT_ATTRIBUTION

## Liên quan
- (không phụ thuộc)

## Được dùng bởi
- hầu hết các file trong src/

- 2026-12-18: `quality.*.ao.samples` (số mẫu GTAO + lọc), Cao `ao.scale` 0,6.

- 2026-12-18 (D22): `quality.max` (mọi núm của mức Tối đa, xem web/README.md "Mức Tối đa"), `wantedQuality()` (q trong URL hoặc lựa chọn đã lưu; loader chạy trước `setQuality` dùng để biết có nạp bản hi-res không). `CFG.active` do stage.js gán.

- (2026-12-19, D26) `CFG.fly = {fwd, back, strafe, levelPitch, flapLift, dive, turnRate, bob}` (bỏ cruise/fast/slow/sink), `CFG.walk.strafe`, `CFG.lookReturn` (giây camera về sau lưng sau khi nhìn quanh). Xem player.js.md.

- (2026-12-19, D27) `CFG.bounds = {inset 60, band 40, push 6, fogBand 130, fogBoost 5, press 12, hintHold 1.5}`; `boundsFromManifest(manifest, inset)` đổi bbox lat/lon -> chữ nhật cảnh (cùng công thức tiếp tuyến cục bộ như pipeline/geo.py). Hiện: x -667..563, z -682..748 m.

## D19 (Cập nhật: 2026-12-21)
- `CFG.chars` {chimlac, hac, co, bocau} + `charOrder`, `defaultChar: 'chimlac'`. Bảng (radius/off/walkR/walkY/step/headH/camDist/.../fly/walk/walkRef/flapRate) và ý nghĩa từng khóa: chú thích ngay trên bảng. `CFG.fly/walk` = giá trị gốc (bồ câu) + thêm `acc, dec, glideAt, glideSink`.
- Số chính: Chim Lạc fwd 12 / lùi 3,5 / ngang 5, quay 2,2; Hạc 10 / 3 / 4, quay 1,7; Cò 11 / 3,2 / 4,5, quay 2,0; Bồ câu 14 / 4 / 6, quay 2,6. `camDistDefault/Min/Max` cũ chỉ còn là mặc định của bồ câu (player dùng `P.camDist...`).

## D18 (Cập nhật: 2026-12-21)
- `CFG.stream` = {range {low 700, high 1000, max 1400} (tầm hiện, m), hysteresis 1.25, unloadDelay 4 s, concurrent 3, attachMs 4, bvhMs 3, collideR 250 (+collideHyst 60) quanh chim, budgetMB {400, 600, 900}, lookAhead 3 s, viewBias 0.35, spawnR 300, planMs 120}. Chú thích từng khóa ngay trên khối.

## D18 S3 (2026-12-21)
- `CFG.stream.budgetMB` = phone 245 / low 370 / high 520 / max 740 (nhân 1,23 sau dựng lại BH5 2026-12-22: cả 72 tile 278 -> 341 MB) (cách đo: web/README.md 'D18 S3 (W2)'); `range.phone` = 450.
Cập nhật: 2026-12-21 — thêm `CFG.stream.batch` (2 = nhóm 2x2 tile dùng chung mesh gộp, xem batch.js).

## Cập nhật 2026-12-22
- `skySunClip` (16): trần texel HDRI nền (stage.loadEnvironment), `bloom` = {0,10 / 0,45 / ngưỡng 6}, `quality.max.godrays.intensity` 0,42: bớt chói khi nhìn về phía mặt trời.

## D31 (2026-12-23)
- `CFG.look` (`exposure`, `grade.{vignette,warm,saturation,lift,contrast,wb,green}`), `CFG.autoExposure` (`key,strength,minEv,maxEv,up,down,every`), theo mức: `autoExposure`, `clouds.{strength,size,speed}`, `bloomThreshold`, `grade`, `water.taps`; Cao có thêm `hfog`, `water`. `CFG.lookOn` do stage.js đặt lúc chạy.
- 2026-12-24 SO ẢNH THẬT (docs/research/photomatch.md): `look.exposure` 1.05 → 0.97; `look.grade` lift 0.035 → 0.09, contrast 0.2 → 0.45, wb [1.03, 1, 0.97] → [1.11, 1.06, 1.085] (trên 1 = điểm trắng; R > B > G bỏ ám vàng xanh), warm 1 → 0.65, saturation 1 → 0.95; `fogDensity` 0.0010 → 0.0008. Áp cho cả Thấp/Cao/Tối đa (look chung). Bản cũ: `web/_shots/photomatch/config.before.js`; `?look=0` vẫn là bản trước D31.
- 2026-12-23 "nhìn gần": `aa` của Cao/Tối đa nay chỉ dùng khi `?taa=0`; TAA + bóng tiếp xúc có số mặc định ở nearfx.js `NEAR_DEFAULTS`, đè được bằng `quality.<q>.taa` / `.contactShadows` (chưa đặt trong file này). `max.csm.cascades/mode` bị `CSM_NEAR` (maxfx.js) thay trừ khi `?csmx=0`.

- 2026-12-24 NẮNG SÁNG: trời DaySkyHDRI067B (ambientCG CC0, 2K 3,7 MB / 4K 13,7 MB; mặt trời đo 39,34°, lệch tâm 0,01°), nắng sunAzimuthDeg 110 / sunElevationDeg 39.3 (9 giờ sáng ngày xuân phân ở Hà Nội), sunColor 0xffe2bc. Cân sáng để bóng cây/nhà tối rõ (~2,5 lần): envIntensity 2.0→1.1, hemi 0.25→0.12, gi.js gik 1.6→1.0, fogColor 0xa3b1bd. Đo trời: `node data/work/rebuild_1224/exr_sun.mjs <exr>`; khảo sát 144 trời: data/work/rebuild_1224/hdri_survey.py + hdri_fetch.py. Bản cũ config: data/work/rebuild_1224/config.before_sun.js. Ảnh kiểm bóng: web/_shots/sun_1224/cmp.jpg.

## Cập nhật 2026-12-24 (trời/hồ)
- 2026-12-24 light_1224: skyBackgroundIntensity 2.6→1.8, thêm skySaturation 1.35, skyTint [0.94,1,1.07] (stage.js patchSky); quality.high/max.water blur/detail giảm gợn, mờ gương (xem web/README.md "Trời, phơi sáng, mặt hồ").
- 2026-12-24: thêm `skySatFade: [0.3, 0.6]` (stage.js patchSky) — khoảng sắc độ mà phần tăng bão hòa trời tắt dần; chỉnh qua URL `&cfg=skySatFade.0:0.25`.
- 2026-12-25: thêm `skyHaze: { amount 0.8, top 25, anti 0.2, r 0.62, g 0.645, b 0.66 }` (stage.js patchSky, giá trị thử đầu, CHƯA chốt); chỉnh qua URL `&cfg=skyHaze.amount:0.9,skyHaze.r:0.5`.
- 2026-12-25 main CHỐT `skyHaze: { amount 0.85, top 25, anti 0.2, r 0.76, g 0.79, b 0.82 }`: giữa bộ hb (màu 0.8, lakeN b/r 1,29 gần ảnh 1,07 nhất) và hc (amount 0.9, che mây trắng gắt). Số b/r ở dth/thaprua không dùng được: ảnh thật gần như không thấy trời, điểm sáng nhất là mặt tiền trắng.

## 2026-12-25 light_1225 (CHƯA kiểm bằng ảnh)
- `skyKnee: { knee 0.7, cap 1.1, disc 2.5 }` — nén mềm độ sáng trời (tuyến tính, sau skyBackgroundIntensity) trên `knee` về `cap`, giữ tỉ lệ màu; đĩa mặt trời (< `disc` độ) giữ nguyên. Chỉnh qua `&cfg=skyKnee.knee:0.5,skyKnee.cap:0.9`; `?knee=0` tắt.
- `autoExposure.skyWeight: 0.15` — trọng số đo sáng của các hàng nhìn trên chân trời (look.js `_rowWeights`); 1 = đo cũ (gồm trời). key/strength/minEv/maxEv/up/down CHƯA chỉnh lại theo cách đo mới.

## Cập nhật: 2026-12-25 (main, light_1225): `streetBounce`
- `streetBounce: { gain: 0.25, open: 0.25, tint: [1.0, 0.88, 0.72] }` (groundmat.js).
- Chọn 0,25 theo đo `web/_shots/light_1225/rawd_regstats.txt` (ô mới, tắt phơi sáng tự động), đường trong bóng ở hangbai:
  - ảnh thật: 59 / b/r 1,21;
  - bản cũ: 52,5 / 1,36;
  - bọc AO + 0,15: 46 / 1,28;
  - bọc AO + 0,25: 53 / 1,10;
  - bọc AO + 0,35: 60 / 0,98, ấm quá.
- `?sb=0` tắt.

## 2026-12-28 sáng phố + bóng (WEB NHANH vòng 2)
- Phương án B (đo ảnh luma đường: ảnh thật hangbai 59, hangda 142, chancam 148, dth 71): `look.exposure` 0.97 -> 1.3; `sunIntensity` 3.4 -> 4.1 (gi.js bounce và CSM max đọc cùng số này, nên cũng ×1.2); `envIntensity` 1.1 -> 1.43.
- `autoExposure`: key -2.5 -> -3.3, strength 0.5 -> 0.35, minEv/maxEv -0.7/0.6 -> ±0.35, up 0.8 -> 2.5 s, down 1.6 -> 1.5 s. Cũ luôn chạm trần +0.6 EV ở phố tối; mới dao động hẹp, chuyển mượt hơn.
- Mới: `shadowIntensity` 0.85, `shadowRadius` 3.5 (stage.js). Tắt: `?ae=0`, `?exp=<số>`, `?shi=1`, `?shr=2.5`.

## 2026-12-29 review_1229
- `shadowIntensity` 0.85 -> 0.75, `hemiIntensity` 0.12 -> 0.2 (bóng có thêm sáng trời; `?shfix=0` = cũ, stage.js đọc).
- `skyHaze` amount 0.85 -> 0.6, màu 0.76/0.79/0.82 -> 0.73/0.78/0.84 (trời bớt sữa hồng); bản cũ giữ ở `skyHazeOld` (`?skyhz=0`).
- Mới `regionEdge: { strength: 1, width: 30, solid: 120, skirt: 900 }` cho sương rìa vùng + váy đất (stage.js `setRegionEdge`; `?edge=0` tắt, `?edge=0.5` nhẹ hơn).

## 2026-12-30 ngân sách stream (chỉ sửa ghi chú, không đổi số)
- `budgetMB` giữ nguyên 245/370/520/740. Đo ha-noi: 72 ô = 630 MB, vòng xấu nhất 591 MB (700 m) / 630 MB (1000 m) → ở Thấp/Cao chính ngân sách giới hạn tầm nhìn: chỗ xấu nhất nạp đủ trong ~405 m (Thấp) / ~570 m (Cao), ở điểm xuất phát ~675 / ~880 m (trước vòng đèn/dây phố: 441 / 651 m).

## 2026-12-30 khoá hiệu năng (perfweb)
- `quality.low/high.shadowEvery` 2, `quality.high.propsFar` 300, `quality.high.water.every` 2, `shadowFit`, `skyHorizon`, `stream.detailFar`.

## 2026-12-31 maxperf (Tối đa nhẹ hơn)
- `quality.max`: `maxPixels` 3,7e6 (trần ảnh vẽ ~1440p, stage.js), `dynres` {min 0,6, step 0,05, target 16,7, down 17,8, up 13,5} (tỉ lệ vẽ động), `ao` scale 1→0,75, samples 16→12, `contactShadows.scale` 0,75 (đè NEAR_DEFAULTS.max), `csm.every` [1,2,2,4] + `csm.sizes` [2048,4096,4096,4096] (maxfx.js), `godrays.samples` 40→24, `waterRes` 1536→1024, `water.grass` false + `water.every` 2.
- IIFE `maxPerfParams()` chạy lúc nạp module: cờ URL trả về số cũ — `?maxperf=0` (tất cả), `pxcap=0`, `dynres=0`, `csmcad=0`, `csmsz=0`, `mres=0`, `aoq=0`, `grq=0`, `mgrass=1`; `?mirror=1` (water.js tự đọc).
