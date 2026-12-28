# So ảnh thật (photo-match) — 2026-12-24

Mục tiêu: đặt camera game đúng chỗ ảnh thật được chụp, chụp cùng khung, so cạnh nhau để tìm chỗ làm game trông giả.

## Nguồn (Wikimedia Commons, giấy phép tự do, KHÔNG Street View)
Tìm bằng API `list=geosearch` quanh hồ / phố cổ / Tràng Tiền (`web/tools/photomatch_refs.py search`), đọc `heading:` trong `{{Location}}`. 964 ảnh tự do có tọa độ, 323 có hướng. Đã chọn 7 (ảnh tải về `data/raw/photo_refs/`, chỉ để máy; chi tiết `refs.json`):

| cam_id | Ảnh | Tác giả | Giấy phép | Chỗ | scene x, z | hướng |
|---|---|---|---|---|---|---|
| dth | [Các tòa nhà cạnh Hồ Hoàn Kiếm 2](https://commons.wikimedia.org/wiki/File:C%C3%A1c_t%C3%B2a_nh%C3%A0_c%E1%BA%A1nh_H%E1%BB%93_Ho%C3%A0n_KI%E1%BA%BFm_2.jpg) | Góc nhọn nào đó | CC0 | Đinh Tiên Hoàng / Lê Lai, phố đi bộ cạnh hồ | 121.5, 165.7 | 107° |
| thaprua | Hồ Hoàn Kiếm, Hà Nội 006.JPG | Phan Minh Tuấn | CC BY-SA 4.0 | Bờ nam hồ nhìn Tháp Rùa | -76.8, 226.0 | 42° |
| lakeN | Hoan Kiem Lake 4123.jpg | Ltn12345 | CC BY-SA 4.0 | Bờ bắc hồ nhìn về nam qua cành cây | 52.6, -210.0 | 195° |
| hangbai | Phố Hàng Bài, Hà Nội 005.JPG | Phan Minh Tuấn | CC BY-SA 4.0 | Hàng Bài nhìn lên Tràng Tiền Plaza | 43.6, 477.9 | 5° |
| opera | Nhà Hát Lớn, Hà Nội 001.JPG | Phan Minh Tuấn | CC BY-SA 4.0 | Nhà Hát Lớn lúc chiều | 462.6, 508.4 | 97° |
| chancam | Phố Chân Cầm, Hà Nội 003.JPG | Phan Minh Tuấn | CC BY-SA 4.0 | Phố cổ phía tây, nắng | -486.0, -140.5 | 74° |
| hangda | Phố Hàng Da, Hà Nội 007.JPG | Phan Minh Tuấn | CC BY-SA 4.0 | Phố cổ phía tây | -595.4, -204.8 | 23° |

URL trang Commons đầy đủ của từng ảnh nằm trong `data/raw/photo_refs/refs.json` (trường `url`). Ghi công khi đăng ảnh: "<tác giả>, <giấy phép>, via Wikimedia Commons".
Thiếu: ảnh nhìn mái phố cổ từ trên cao và ngõ hẹp (Hàng Đường / Hàng Lược có ảnh tốt nhưng nằm ngoài bbox vùng `ha-noi`, z ≈ -890). `verify`: vị trí GPS điện thoại có thể lệch 5–20 m, cần chỉnh tay `cam_*` sau khi xem ảnh đầu.

## Cách làm
- Camera: x/z từ lat/lon theo `pipeline/geo.py` (gốc 21.0288, 105.8525; +X đông, −Z bắc). yaw game = 360 − hướng la bàn. Mắt cao 1,7 m trên mặt đầu tiên bên dưới (tia dọc). Góc dọc 50° cho ảnh 4:3 (điện thoại ~26 mm), 60° cho ảnh vuông. Chim ẩn, đứng im.
- Chụp: `sh web/_shots/photomatch/run.sh <variants.json> <outdir> high max` (giữ khóa GPU, headless, giới hạn khung, 1 lần tải game mỗi mức, mọi chỗ + mọi biến thể màu trong cùng phiên). Biến thể màu đặt thẳng lên uniform, không sửa file.
- Ghép + số liệu: `python web/tools/photomatch_compose.py web/_shots/photomatch/raw web/_shots/photomatch cur fog50 punch warm` → `web/_shots/photomatch/<id>_<q>_<variant>.jpg` (thật | game), `stats.json` (luma, contrast, p2/p98, bão hòa, R/G, B/G theo dải trời / nhà / đất).

## Trạng thái (13:30)
- Lượt 1 (`run1.log`, camera GPS gốc): ảnh ghép `web/_shots/photomatch/run1/`. Lỗi đặt camera: tia đất bắn từ 60 m trúng mái → Hàng Da đứng trên mái 9,8 m. Đã sửa `photomatch.mjs`: tia từ 6 m (dưới mái), in `over` (vật trên đầu).
- Chỉnh camera (`refs.json` `cam_x/cam_z/cam_yaw/cam_pitch/cam_note`, chép sang `views.json`) bằng `web/tools/photomatch_site.py` (đường OSM gần nhất, trục đường, trong nhà?, hướng tới công trình) + điểm tụ / đường chân trời trong ảnh: Hàng Bài GPS nằm sai bên đường (sang vỉa hè đông), Hàng Da GPS trong nhà (ra lòng đường), Tháp Rùa ra sát mép nước 7 m, Chân Cầm vào giữa đường, góc ngửa theo chân trời. Sau lượt 3 còn chỉnh nhẹ Hàng Bài (lùi khỏi tường 3 m) và Chân Cầm (bị góc nhà che) — CHƯA chụp lại.
- Lượt 2 (`run2/`, biến thể t1–t3), lượt 3 (`run3/`, `old` = màu cũ, `t5`, `cur` = màu mới đã ghi vào config.js; Cao, Tối đa, Thấp). Ảnh trước/sau: `web/_shots/photomatch/run3/<id>_<q>_ba.jpg` (thật | cũ | mới).

## Chỉnh màu (đã áp vào `web/src/config.js`, chung cho Thấp/Cao/Tối đa)
| | trước | sau |
|---|---|---|
| look.exposure | 1.05 | 0.97 |
| look.grade.lift | 0.035 | 0.09 |
| look.grade.contrast | 0.2 | 0.45 |
| look.grade.wb | [1.03, 1, 0.97] | [1.11, 1.06, 1.085] (trên 1 = điểm trắng; R > B > G bỏ ám vàng xanh) |
| look.grade.warm | 1.0 | 0.65 |
| look.grade.saturation | 1.0 | 0.95 |
| fogDensity | 0.0010 | 0.0008 |
autoExposure, hfog, hằng phối cảnh không khí trong stage.js: giữ nguyên (sương ×0,75 gần như không đổi số liệu).

Số liệu trung bình 7 ảnh, Cao (toàn khung): ảnh thật / cũ / mới — luma 112 / 122 / 115; tương phản 65 / 51 / 61; p2 (điểm đen) 11 / 31 / 15; p98 244 / 218 / 231; bão hòa 0,216 / 0,207 / 0,251; R/G 0,981 / 0,969 / 0,967; B/G 0,963 / 0,907 / 0,958. Dải nhà B/G 0,883 / 0,849 / 0,882. Tối đa (cũ → mới): luma 118 → 112, tương phản 51 → 60, p2 29 → 13, B/G 0,909 → 0,960. Thấp: luma 118 → 117, tương phản 51 → 61, p2 32 → 18, B/G 0,906 → 0,958 — ba mức đi cùng hướng. Còn lệch: bão hòa hơi cao (gợi ý saturation 0,88, CHƯA chụp kiểm); dải trời sáng hơn ảnh (150 so 122, do HDRI, không phải chỉnh màu); dải đất tối hơn (75 so 105, do hình: nước/cỏ/đường khác ảnh).

## Khoảng cách lớn nhất (xếp theo mức làm game trông giả, từ ảnh ghép lượt 1–2)
Ảnh ghép: `web/_shots/photomatch/<id>_high_cur.jpg` (lượt 1 camera GPS gốc ở `web/_shots/photomatch/run1/`). Số liệu trung bình 7 ảnh, lượt 1 (Cao, `cur`) so với ảnh thật.

1. **Công trình nổi tiếng thành hộp trơn** (rất nặng). Nhà Hát Lớn (`opera`) là khối trắng cửa sổ lỗ nhỏ, không cột, không vòm, không mái đá đen; Bưu điện trên Lê Thạch (`dth`) là hộp 3 tầng vàng xanh rêu, cửa chớp xanh lá, thiếu tầng mái mansard, vòm tầng trệt, gờ phào; Tràng Tiền Plaza (`hangbai`) thiếu dãy vòm, mái hiên, đèn lồng. Người Hà Nội nhận ra ngay. Sửa: mô hình riêng cho 4–6 công trình Pháp (Nhà Hát Lớn, Bưu điện, Tràng Tiền Plaza, Bắc Bộ Phủ, Nhà thờ Lớn) vào `landmarks.glb`; với nhà OSM có `historic`/kiểu Pháp: bộ mặt tiền thuộc địa (tầng trệt vòm, cột áp tường, gờ phào, mái mansard, màu kem/vàng chanh). Chủ: pipeline landmarks (`data/raw/landmarks`, `pipeline/build_city.py`) + `buildingmat.js`.
2. **Phố trống trơn, không có đời sống** (rất nặng). Ảnh phố cổ (`chancam`, `hangda`, `hangbai`) có hàng chục xe máy dựng kín vỉa hè, người đi, ô tô, biển hiệu kín tầng trệt, mái hiên, cờ, hộp công tơ điện và bó dây trên cột. Game: đường trống, tầng trệt là tường đặc với cửa sổ song sắt. Sửa: xe máy dựng (đang làm, ~35–40 xe/100 m là đúng mức ảnh), tầng trệt mở (cửa cuốn mở, hàng hóa, đèn trong nhà), biển hiệu mỗi mặt tiền, cờ đỏ sao vàng, hộp công tơ + bó dây trên cột. Chủ: xe máy (bikes.*), props/near_detail, `buildingmat.js`.
3. **Cây đường phố** (nặng). Ảnh: sấu / xà cừ cao 12–20 m, tán phủ kín lòng đường, bóng nắng loang lổ trên mặt đường (`chancam`, `hangda`, `dth`, cành đổ xuống mặt hồ ở `lakeN`, `thaprua`). Game: phố cổ gần như không cây; cây có thì thấp, lá to kiểu hoạt hình (cây bờ hồ ở `thaprua` có lá to bằng nửa khung hình, che Tháp Rùa), thân to bằng cột; hàng cây bờ xa cao bằng nhau như hàng rào. Sửa: cây hàng phố theo OSM/khoảng 8–10 m, tán vươn ra lòng đường, lá nhỏ, bóng đổ loang. Chủ: cây vòng 2.
4. **Mặt đường quá sáng, trơn** (nặng). Ảnh: nhựa đường xám đậm (dải đất `dth` luma 74), vạch kẻ trắng, vỉa đá, lá rụng. Game: nhựa xám sáng (luma 109 ở `dth`), không vạch, gạch vỉa hè ô to tương phản mạnh. Sửa: albedo nhựa ~0,08–0,10, vạch tim/làn, vỉa hè ô nhỏ hơn và ít tương phản, vết bẩn dọc rãnh. Chủ: vật liệu đường (pipeline đường + texture mặt đất).
5. **Mặt tiền nhà ống sai chất** (nặng). Nghi thêm: chân nhà lấn lòng đường (Chân Cầm trong game hẹp hơn ảnh, camera giữa đường vẫn sát góc nhà). Ảnh: mặt tiền hẹp ~4 m, mỗi nhà một màu, ban công sắt, cây cảnh, cửa kính, gạch ốp. Game: tường dài liền nhiều nhà một kiểu, vữa bẩn + mảng gạch tróc lặp lại, cửa sổ nhỏ rải đều; mặt tiền Bưu điện bão hòa quá (dải nhà `dth` sat 0,37 so 0,22, B/G 0,68 so 0,85 = vàng xanh). Sửa: chia lô hẹp, đổi màu theo lô, bớt vết tróc gạch, ban công + cây. Chủ: `buildingmat.js` / texture mặt tiền.
6. **Nắng thấp, phố luôn trong bóng; trời nhiều mây xám** (nặng–vừa). Nắng game cao 18° từ tây tây nam → lòng phố cổ gần như luôn trong bóng, mặt tiền xám phẳng; ảnh thật chụp lúc nắng cao 30–60°: mảng nắng gắt, bóng cây loang lổ, tương phản sáng/tối mạnh (`chancam`, `hangda`, `hangbai`). Sửa: nắng cao ~35–45° (cần HDRI khớp nắng) hoặc thêm một mốc giờ sáng. Chủ: `config.js` sunElevationDeg/HDRI + `stage.js` (ngoài phần chỉnh màu). Ảnh trời quang mờ, xanh nhạt; ảnh chiều (`opera`) xanh đậm. Game: HDRI mây tích xám, dải trời sáng hơn (144 so 122) và nhạt (bão hòa 0,185 so 0,27). Sửa: HDRI trời quang hơn hoặc giảm `skyBackgroundIntensity` ~0,85×; xanh hơn đến từ cân trắng (mục 8). Chủ: `stage.js` (HDRI, ngoài phạm vi chỉnh màu).
7. **Ảnh phẳng: đen bị nâng, trắng không tới** (vừa, đã chỉnh màu). p2 28 so 11, p98 217 so 244, độ tương phản 52 so 65. Chủ: chỉnh màu (`config.js` look.grade) — xem "Chỉnh màu".
8. **Ngả vàng** (vừa, đã chỉnh màu). B/G 0,887 so 0,963 (trời 0,92 so 0,99, đất 0,92 so 1,0): `wb` [1.03, 1, 0.97] + `warm` cộng vàng vào vùng sáng. Chủ: chỉnh màu.
9. **Mặt hồ** (vừa). Ảnh: hồ xám ngọc, sáng, phẳng, phản chiếu mềm bờ xa. Game: tối hơn, gợn cao tần, phản chiếu mây rõ như gương vỡ. Sửa: nước sáng hơn, gợn nhỏ và êm hơn ở xa, phản chiếu mờ dần. Chủ: `water.js` (agent cây vòng 2 đang giữ).
10. **Xa mờ quá, toàn thành phố một màu sương** (nhẹ). `lakeN`: bờ nam xa trong game mờ trắng, ảnh vẫn thấy cây xanh đậm, nhà rõ; nhà cao xa (Hàng Bài) hiện dải kính sọc lạ. Sửa: sương ít đi (`fogDensity` 0.0010 → 0.0008), nhà cao mới xem lại sau nhà kính. Chủ: chỉnh màu + `glass.js`.
