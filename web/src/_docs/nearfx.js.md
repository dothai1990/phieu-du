# nearfx.js

Cập nhật: 2026-12-31

Lắp bóng tiếp xúc + TAA ("nhìn gần không giả") vào chuỗi hậu kỳ của stage từ bên ngoài, theo mức chất lượng.

## Bản đồ
- `NEAR_DEFAULTS`: số mặc định mỗi mức. Thấp: tắt cả hai. Cao: bóng tiếp xúc 12 bước / 0,5 m / 35 m / target 0,75; TAA alpha 0,9. Tối đa: 16 bước / 0,6 m / 60 m / target đủ; TAA alpha 0,92, nét 0,3. `CFG.quality.<q>.contactShadows` / `.taa` (nếu có) đè lên.
- `installNearFx(stage)`: gọi 1 lần sau khi composer có (stage.js). Đăng ký `stage.onQuality`: tạo pass khi lần đầu cần (Thấp không tạo gì), bật/tắt, cập nhật số; TAA bật thì tắt FXAA/SMAA (listener chạy sau phần AA của `setQuality`). Bọc `composer.render` để TAA lệch camera quanh cả khung. Trả `stage.nearfx = { cs, taa }`.
- Cờ URL: `?cs=0|1`, `?taa=0|1` (0 = về AA cũ của mức; 1 ở Thấp mượn số Cao), `?taasharp=<0..1>`.

## Liên quan
- contactshadow.js, taa.js; maxfx.js (`CSM_NEAR`, bóng nắng gần sắc hơn, `?csmx=0`).
- stage.js: dùng `composer`, `gtao`, `bloom`, `fxaa`, `smaa`, `camera`, `sunDir`, `params`, `onQuality`.

## Được dùng bởi
- stage.js (`installNearFx(this)` cuối `_buildComposer`) — trước khi móc vào stage, harness `web/_shots/postfx/harness.js` tự import và lắp.

## 2026-12-31 maxperf
- Tối đa: `quality.max.contactShadows.scale` 0,75 (config) đè `NEAR_DEFAULTS.max.scale` 1 (`?aoq=0` = cũ). TAA nhận `keepOnResize` (`?taakeep=0` = reset như cũ).
