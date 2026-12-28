# look.js

Phơi sáng tự động (mắt thích nghi) và bóng mây trôi trên mặt đất — phần "camera và màu" của D31 (2026-12-23).

## Bản đồ
- `cloudU` — đối tượng `{x,y,z,w}` dùng chung (cùng một tham chiếu) trong uniform `cloudP` của mọi vật liệu có ánh sáng: x,y = độ trôi, z = 1/cỡ mây (m), w = độ đậm (0 = tắt, shader bỏ qua nhiễu).
- `patchCloudShadows(sunDir)` — vá chunk của three MỘT LẦN trước khi biên dịch: `fog_pars_fragment` thêm `cloudP` + `cloudShade()` (nhiễu giá trị 2 lớp, chiếu theo tia nắng lên tầng mây cao 600 m), `lights_fragment_begin` (và `CSMShader.lights_fragment_begin` của mức Tối đa) nhân `directLight.color *= cloudK`. Vị trí thế giới lấy từ `vFogDir` (bản vá sương ở stage.js) nên chỉ vật liệu có sương mới có bóng mây. Thêm `cloudP` vào `ShaderLib.{standard,physical,lambert,phong,toon}` và `UniformsLib.fog`.
- `updateClouds(dt, cfg)` — mỗi khung: cfg = `CFG.quality.*.clouds` hoặc null (tắt).
- `ExposurePass` — pass của EffectComposer, đặt ngay trước OutputPass (khung HDR tuyến tính). Thu khung về lưới 32x18 log2 độ sáng (16 mẫu/ô, target 8 bit), cứ `every` khung đọc ngược bất đồng bộ (`readRenderTargetPixelsAsync`, không chặn GPU), lấy trung bình có trọng số giữa khung trong dải 8–92 %, đặt `renderer.toneMappingExposure` tiến dần về `base * 2^((key - lum) * strength)` (kẹp `minEv..maxEv` stop, hằng thời gian `up`/`down` giây). Lần đọc đầu sau `reset()` nhảy thẳng (không mờ dần khi vào game).

## Liên quan
- `stage.js` — tạo pass, gọi `patchCloudShadows`, `updateClouds`, bật/tắt theo mức.
- `config.js` — `CFG.autoExposure`, `CFG.look`, `quality.high/max.autoExposure`, `.clouds`.
- `three/addons/csm/CSMShader.js` — chuỗi chunk được vá tại chỗ.

## Được dùng bởi
- `stage.js` (duy nhất).

## Ghi chú
- Mẹo uniform dùng chung: `UniformsUtils.clone` giữ nguyên đối tượng thường (không phải Vector4) theo tham chiếu, và three gửi mọi giá trị có `.x` dạng vec4 → đổi `cloudU` một lần là mọi vật liệu thấy. ShaderMaterial tự dựng (không merge `UniformsLib.fog` sau khi vá) có `cloudP` = 0 → không có bóng mây, không lỗi.
- Cờ URL: `?look=0` (tắt toàn bộ D31), `?ae=0` (chỉ tắt phơi sáng tự động), `?clouds=0`, `?exp=<số>` (phơi sáng cố định, tắt tự động).
- Thấp: mã có trong shader nhưng `cloudP.w = 0` → một nhánh uniform, không tốn.

## 2026-12-25 light_1225 (CHƯA kiểm bằng ảnh)
- `ExposurePass.camera` (stage.js gán) + `_rowWeights()` gọi mỗi lần đo: hàng lưới có tâm nhìn cao hơn chân trời (độ cao = pitch + atan(ndcY·tan(fov/2)), smoothstep -1..4°) nhân `opts.skyWeight` (CFG 0.15); trọng số giữa khung cũ nay ở `this.centre`. Lý do: trời sáng gấp 5–20 lần phố và chiếm 0–60 % khung → ev nhảy 0,6–1,45 giữa các góc (chạm cả hai đầu kẹp minEv/maxEv), phố dưới trời rộng bị tối.
