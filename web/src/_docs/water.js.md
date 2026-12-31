# water.js

Cập nhật: 2026-12-31

Mặt hồ Hoàn Kiếm (hồ phẳng lặng trong thành phố): vật liệu thường + phản chiếu bầu trời + gợn sóng nhỏ, chậm (Thấp) hoặc three Water phản chiếu cảnh (Cao). Bản đồ pháp tuyến sóng sinh bằng code.

## Bản đồ
- makeRippleNormalMap(size, tilt): tổng sóng sin, chuẩn hóa theo độ dốc RMS `tilt` (0.25) nên gợn nhẹ
- footprintToXY(): hình hồ (x,z) -> mặt phẳng XY để xoay -90 độ quanh X
- Lake: setQuality, update, rayMesh, `reflectionHide` (danh sách mesh tạm ẩn trong pass phản chiếu; nhớ trạng thái visible cũ để trả lại), `reflectionHooks` ({before(camera), after()} gọi quanh pass phản chiếu: cây đổi sang impostor)
- Thấp: UV 5 m/ô, normalScale 0.17, màu lục nâu 0x5d6e4e (sáng hơn từ 2026-12-18: với HDRI + tone map mới màu cũ 0x3f4d36 ra xanh đen), metalness 0.5, roughness 0.03, trôi 0.004 ô/giây
- Cao: Water.js với `size` = 20 (ô ~5 m), distortionScale 0.25, thời gian ×0.12, màu 0x3a5030, phản chiếu nhân (0.72,0.84,0.62) cho hơi lục nâu; thay `rf0` 0.02 -> 0.14 trong shader để phản chiếu rõ như gương ở góc nhìn dốc

## Liên quan
- stage.js, config.js (waterRes), vendor Water.js
- main.js gán `lake.reflectionHide` (GroundTile_* và tile xa hồ > 450 m; mặt đất nhìn từ dưới là mặt sau nên không cần vẽ)

## Được dùng bởi
- main.js, world.js (`world.setWater(lake.rayMesh)`)

## Ghi chú
- Sửa nước đen ở chất lượng Thấp: `footprintToXY` thiếu pháp tuyến nên vật liệu có đèn ra đen; nay thêm pháp tuyến (0,0,1).
- Trước 2026-12-17 (đợt 3) sóng quá mạnh (độ dốc ~2.5, UV 40 m, Water.js size 0.03 = ô 3,4 km) nên hồ như biển động.

- 2026-12-18: chuỗi hậu kỳ trong stage.js; Water.js vẽ phản chiếu lồng trong RenderPass (nó tự khôi phục render target). Phản chiếu ở không gian tuyến tính, tone map chỉ ở OutputPass nên màu nước khớp phần còn lại. Trời phản chiếu = HDRI.

- 2026-12-18: main.js nhét thêm vào `reflectionHide`: mọi mesh `*_NoCol`, mesh nhỏ (bán kính cầu bao <= 4 m) ngoài landmarks, lá cỏ. Cây vẽ bằng impostor (trees.js `userData.reflection`). Pass phản chiếu trước đây vẽ lại ~330k tam giác cây LOD0.

- 2026-12-18 (D22): mức max = `cfg.water`: gương `waterRes` 1536, làm mờ gương 12 mẫu (bán kính `water.blur` px, rộng dần theo khoảng cách) và lớp gợn mịn thứ năm trong `getNoise` (`water.detail`), anisotropy 16 cho bản đồ pháp tuyến; trong gương có cây (LOD0 gần, impostor xa; `water.trees`) và cỏ (`water.grass`: `onBeforeRender` bỏ `stage.grassRoot` khỏi danh sách ẩn). Đổi `waterRes`/mức max thì dựng lại Water (`highKey`).

## W1b
Cập nhật: 2026-12-21
- D18 W1b: `Lake.box` (xz của mặt nước) + `distToWater(x, z)`; main.js loại mesh tile khỏi gương hồ khi cách hộp nước > 350 m (v1 vẫn 450 m từ tâm hồ).

## D31 mặt hồ thật (2026-12-23)
- `_patchLook(w)` (Cao + Tối đa, tắt bằng `?look=0`): nước hồ đục xanh ngọc/olive như hồ thật. Màu thân nước `waterColor 0x4c5434` x `uBody` 1,9 (sáng theo trời, không còn scatter phụ thuộc góc nhìn), Fresnel sàn `rf0` 0,14 → 0,06 (nhìn xuống thấy thân nước đục, nhìn xiên thấy gương phố/cây/trời), phản chiếu nhân `uTint (0,8, 0,86, 0,7)` (đục nâu-xanh, không xanh lá chói), đốm nắng x0,6, `distortionScale` 0,25 → 0,11.
- Gợn theo mảng ~250 m: một mẫu normal map tần số rất thấp làm độ gợn đổi 0,28–1,05 (mảng lặng như gương cạnh mảng gợn gió) → hết lặp ô normal map.
- `_patchMax` nay dùng cho cả Cao (`cfg.water.taps` = 6 mẫu mờ, Tối đa 12). Khóa dựng lại gương: `waterRes + 'x' + taps + 'L'`.

## 2026-12-24 (hồ nhận bóng cây/nhà, Cao/Tối đa)
- Trước: mặt hồ gương `w.receiveShadow = false` → bóng cây ven hồ (nắng chiếu về phía hồ) rơi xuống nước thì mất; ảnh A/B nhìn thẳng xuống: chỗ hồ không đổi khi tắt bóng cây (web/_shots/treeshadow2/cmp_top.jpg).
- Nay `_patchShadow(w)`: `receiveShadow = true`; trong bóng: mất phần nắng khuếch tán + vệt nắng phản chiếu, thân nước giữ `uShAmb` 0,42 (ánh trời), ảnh phản chiếu tối nhẹ (×0,85). Chỉ thêm vài phép tính, không thêm lượt vẽ. `?lakeshadow=0` = như cũ. Thấp (mặt hồ `low`) không đổi.
- Nếu three đổi dòng `vec3 albedo = mix(...getShadowMask()...)` thì bản vá tự bỏ qua (cảnh báo console).

## Cập nhật 2026-12-24 (trời/hồ)
- 2026-12-24 photo-match: look waterColor 0x52634a (trước 0x3b4d33), uBody 0.95 (0.6), uRefMax 0.6 (trần Fresnel, mới), distortionScale 0.06 (0.11), size 12 (20), rip 0.22..0.75 (0.28..1.05). Thấp không đổi; _patchShadow giữ.
- 2026-12-25 (light_1224 tune l2, ảnh `web/_shots/light_1224/cmp/lake_tune.jpg`): look waterColor 0x6a7a68 (xám xanh lục), uBody 1.1, uRefMax 0.35 (gương chỉ còn bóng bờ cây/Tháp Rùa mờ, mây gần như hết), uTint (0.66,0.76,0.6), size 20 cho cả hai mức (gợn nhỏ như ảnh thật). Thấp không đổi.
- 2026-12-25 main: uRefMax 0.35 → 0.45, uTint (0.66, 0.76, 0.6) → (0.62, 0.76, 0.72). Lý do: l2 trong ảnh lakeN ra màu ô-liu/kaki và tối hơn hẳn ảnh thật (nước xám-xanh nhạt, phản chiếu trời).

## 2026-12-28 màu hồ xanh xám (WEB NHANH vòng 2)
- Hằng `LK_NEW` (`?lk=0` = màu cũ). Mới: waterColor 0x6a7a68 -> 0x648682, uTint (0.62,0.76,0.72) -> (0.78,0.86,0.88), uRefMax 0.45 -> 0.5, uBody 1.1 -> 1.05, sunColor 0xffe2b8 -> 0xfff4ea (trung tính hơn).
- Đo (data/work/quick_1228/lakestats.py, ánh sáng B): lakeN khung nước game (163,170,161) b/r 0.99 -> (176,186,189) b/r 1.07; ảnh thật (164,178,176) b/r 1.07. Hồ hơi sáng/xanh dương hơn ảnh thật một chút.

## 2026-12-30 gương vẽ cách khung (perfweb)
- `cfg.water.every` (Cao 2, Tối đa 1): gương chỉ vẽ lại ở khung chẵn (`stage.frameNo`), giữ ảnh + `textureMatrix` cũ (điểm trên mặt nước vẫn khớp). `_mirrorDue` vẽ ngay khi máy ảnh dịch > 1,5 m, xoay > 2,5° hoặc đổi ống kính. Ống kính gương rộng hơn chút (`MIRROR_PAD` 0.92) để mép khung không hở khi xoay; lượt gương tắt `scene.matrixWorldAutoUpdate` (ma trận đã cập nhật trong khung). `?mirror=1` = cũ, `?mirror=<n>`.

## 2026-12-31 maxperf (không sửa code)
- Tối đa giờ: `waterRes` 1024 (gương đã mờ 8 px), `water.every` 2 (gương cách khung như Cao), `water.grass` false (cỏ không vẽ trong gương). Cờ cũ: `?mres=0`, `?mirror=1`, `?mgrass=1`.
