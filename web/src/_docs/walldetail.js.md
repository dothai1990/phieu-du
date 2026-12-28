# walldetail.js

Cập nhật: 2026-12-23 (vòng "nhìn gần không giả")

**Mục đích**: chi tiết ảnh thật cho tường (buildingmat.js) và mặt đất (groundmat.js) khi nhìn gần (dưới ~26 m). Ở xa giữ nguyên shader toán cũ.

## Bản đồ
- `WD.uniforms`: `uWDA` (mảng ảnh màu, sRGB), `uWDN` (mảng: pháp tuyến x, y + độ nhám), `uWDOn` (1 khi ảnh đã lên GPU và mức ≥ Cao), `uWDD` (đủ chi tiết từ 12 m, hết ở 26 m; `?wdn=&wdf=`), `uWDK` (độ mạnh, `?wdk=`), `uWDX` (phần rẻ), `uWDS[6]` (mét mỗi ô ảnh), `uWDM[6]` (màu trung bình từng lớp).
- `wdQuality(bq)` / `wdWatch(u)`: buildingmat gọi `wdWatch(U.uBQ)`; khi `uBQ` đổi: Thấp → tắt, không tải; Cao → tải bản 512; Tối đa → bản 1024 (đang tải thì giữ bản cũ trên màn hình). Ảnh tải lười, chỉ khi cần.
- `loadArrays(size)`: đọc `assets/walldetail/{meta.json, alb_<size>.jpg, nr_<size>.jpg}` (dải dọc, mỗi lớp một ô vuông) → `DataArrayTexture` (mipmap, lặp, anisotropy 8).
- GLSL `WD_CORE`: `wdSample(uv, gx, gy, lớp, ...)` = lát lục giác (Mikkelsen 2022, chỉ dịch ngẫu nhiên theo ô lục giác, trọng số theo độ sáng): 3 lần lấy × 2 ảnh = 6 lần lấy mẫu, dùng `textureGrad` với đạo hàm lấy ở ngoài nhánh.
- Tường: `WD_WALL_DECL` (đặt TRƯỚC FACADE: biến `gWPeel`, `gWM`, `gWN/gWW`, `gWR/gWRw`, hàm `wdWallMask`) và `WD_WALL` (đặt SAU FACADE: `wdLayer`, `wdWall`). `WD_NORMAL` (cộng pháp tuyến ảnh theo khung tường gDPX/gDPY), `WD_ROUGH`.
- `wdWall()`: (1) rẻ, mọi mức: tầng cao bạc nắng (sáng + nhạt màu), màu trôi chậm dọc mặt tiền; nhà kính hiện đại (kiểu 3, kind 0): mỗi tấm kính nghiêng lệch chút (phản chiếu gãy từng tấm), gợn sóng nhẹ, đố nhôm nổi 3 cm, tấm nhôm ô spandrel có mạch ghép + đổi tông từng tấm + phản chiếu nhẹ (`gGlR`). (2) gần, ≥ Cao: ảnh tường theo lớp của lô (`wdLayer`): nhà ống/cũ/tập thể = vữa hoặc sơn bong; ~20 % nhà ống ốp gạch men tới tầng 2; Pháp = vữa; hiện đại/tiện ích = bê tông; tường hông = vữa hoặc bê tông trần; chỗ bong (`gWPeel` từ weatherWall) = gạch đỏ ảnh. Rêu/mốc chân tường theo hạt ảnh. Chỉ áp ở phần "tường trơn" (`gWM`: màu facade0 giữ nguyên sắc độ của màu tường đã làm cũ).
- Mặt đất: `WD_GROUND` (`wdGround(c, toạ độ thế giới, lớp, độ mạnh)`: chỉ mặt nằm ngang, dưới 26 m), `WD_GNOR` (nghiêng pháp tuyến theo thế giới như cỏ), `WD_GROUGH`.
- 2026-12-24 (chi phí shader): phần ảnh (`WD_CORE` = `wdSample`, khối ảnh trong `wdWall`, `WD_NORMAL/ROUGH`, `WD_GROUND/GNOR/GROUGH`) chỉ ghép vào shader khi mức lúc mở trang là Cao/Tối đa (`PHOTO`, theo `wantedQuality()`, `?wd=1` ép bật). Thấp chỉ còn `WD_BASE` (uniform + `wdH2`) + phần rẻ. Đổi Thấp → Cao trong game: phải tải lại trang mới có ảnh (giống interior.js `INT_ON`). `WD_PHOTO` xuất ra cho file khác.
- `?wd=0`: bỏ hẳn GLSL (hàm rỗng giữ móc hợp lệ) → so A/B thật, cả thời gian biên dịch.

## Lớp ảnh (web/assets/walldetail/, ambientCG CC0, `web/tools/walldetail_pack.py`)
0 Plaster003 (vữa) · 1 PaintedPlaster017 (sơn bong) · 2 Bricks097 (gạch cũ) · 3 Concrete034 (bê tông, cũng cho vỉa hè) · 4 Tiles036 (gạch men ốp) · 5 Asphalt031 (nhựa đường). Ảnh màu đã lọc bỏ tần số thấp (chia cho bản mờ) nên không lộ mảng lặp.

## Liên quan
buildingmat.js (móc, ghi chú "walldetail"), groundmat.js (vỉa hè + nhựa đường), web/tools/walldetail_pack.py, config.js không cần.

## Được dùng bởi
buildingmat.js, groundmat.js

## Ghi chú
- Không đụng ô ảnh atlas mặt tiền (vẫn ≤ 2 chỗ lấy mẫu atlas); ảnh mới nằm ở 2 sampler riêng, 1 chỗ gọi `wdSample` cho tường, 1 cho mỗi vật liệu đất.
- Ghi công: đã có dòng "Textures: ambientCG (CC0)" trong manifest (pipeline/write_manifest.py), không cần thêm.
