# frenchfacade.js

Cập nhật: 2026-12-24 (vòng "nhà quanh hồ đúng thật")

**Mục đích**: 2 bộ mặt tiền vẽ bằng toán cho shader nhà (buildingmat.js): **nhà Pháp** (vữa kem/vàng, trụ áp tường, gờ tầng, khung cửa đắp nổi, đầu cửa vòm + ô kính quạt + đá khóa hoặc mi cửa phẳng, bậu, lan can con tiện tầng 1, tầng trệt trát vạch + chân đá + gờ, dãy vòm hoặc cửa kính cao có ô thoáng) và **nhà ống hiện đại** (ốp gạch men / tấm nhôm / sơn, cửa nhôm kính lớn trượt, có khi song inox, tầng ban công lan can kính + thép, biển to tầng 1 chữ không đọc được (D25), biển dọc một bên). Chỉ ALU, không lấy mẫu texture, không thêm chỗ lấy mẫu atlas.

## Bản đồ
- `FK_ON`, `fkU` (uniform `uFKit` = chế độ, `uFKitTube` = tỉ lệ nhà ống nhận bộ hiện đại). `?fkit=0` tắt hẳn (mọi chuỗi rỗng = shader cũ), `?fkit=1` chỉ lô có dữ liệu thật (mã 6/7), mặc định `2` = lô dữ liệu + mọi lô Pháp + 40 % lô ống (`?fkittube=`).
- `FR_DECL` (trước `facade0`): `gKit`, `frTone` (bảng màu Pháp Hà Nội), `frGround`, `frUpper`, `frOverlay`, `shFacade`.
- `FR_MAIN` (ngay sau khi giải `sty`): mã 6 → `gKit=1, sty=2`; 7 → `gKit=2, sty=0`; chế độ 2: lô Pháp `gKit=3`, lô ống (không có ban công đúc thật `gCB`) theo băm seed `gKit=4`.
- `FR_TONE` (sau `Lw`): lô Pháp đoán (gKit 3) kéo màu tường về kem/vàng 72 %; lô có dữ liệu giữ màu từ pipeline.
- `FR_KIT` (nhánh Pháp, sau `vec2 q`): tầng trệt bộ mới (không chạy ở ô near có cửa 3D: `gPW > 0.5`), trụ + gờ tầng dưới cửa.
- `FR_AFTER` (sau cửa ảnh và sau cửa vẽ tay): viền/đầu cửa/bậu/lan can rồi `return`.
- `SH_KIT` (trước phần nhà ống/cũ/tập thể): tầng trên của lô gKit 2/4; tầng trệt (dải cửa hàng POI) giữ như cũ.

## Luật giữ nguyên
- Ô cửa sổ tầng trên của nhà Pháp ĐÚNG chỗ cũ (`ww=min(bwid*0.42,1.25)`, `wh=0.62 fh`, bậu `0.32 fh`) = `pipeline/wlayout.py` → cửa 3D gần vẫn khớp. Bộ chỉ vẽ thêm xung quanh.
- Nhịp nhà ống hiện đại = nhịp ống cũ (`bwid/bxl/bi`); cửa vẽ nhân `gPWw` (ô near có cửa 3D thì tắt).
- Dãy vòm: `fract(seed*0.731) < 0.4` và tường ≥ 14 m (pipeline `facadestyle.fit_seed` chọn seed để khớp dữ liệu).

## Liên quan
buildingmat.js (10 dòng `[facades]`), pipeline/facadestyle.py (mã 6/7, seed vòm, gờ/trụ thật), pipeline/facade_ref.py (dữ liệu), data/raw/facades/ha-noi.json.

## Được dùng bởi
buildingmat.js

## Ghi chú
Bản buildingmat.js trước khi vá: `data/work/facades/buildingmat.orig.js`; vá lại: `python data/work/facades/patch_bm.py` (bỏ qua nếu đã vá). Khóa chương trình thêm `fk1`.

**Cập nhật: 2026-12-24 (main)**: mặc định `MODE` tạm = 0 (tắt, GLSL không chèn) cho tới khi kiểm biên dịch trong trình duyệt bằng web/_shots/facades/run.sh (chạy fkit=0 và fkit=2 tường minh); kiểm xong đặt lại 2.

## Vòng 2 (2026-12-24 18:40) <!-- facades-r2 -->
- Khung cửa Pháp tách 2 hàm: `frPre` (viền, đầu vòm + ô kính quạt + đá khóa / mi phẳng, gờ bậu, ô dưới bậu) vẽ TRƯỚC cửa sổ, nên lá chớp (ảnh atlas hoặc thủ tục) phủ lên viền như thật — trước đây viền vẽ đè cắt ngang lá chớp ảnh; `frBal` (lan can đá tầng 1) vẽ SAU cửa. `gFrGl` mang kính ô quạt sang `gl`.
- Giảm biên dịch: nhánh Pháp trong buildingmat.js nay chỉ có MỘT chỗ gọi bộ Pháp sau cửa (trước: 2 chỗ → frOverlay bị chép 2 lần khi inline). Đo (web/_shots/facades/compile2.txt): fkit0 17,1 s → fkit2 25,0 s, thêm 7,9 s (lần trước 20,4 → 27,4 s, thêm 7,0 s; máy đang tải nặng nên số dao động, chưa chứng minh nhanh hơn).
- Mặc định vẫn `MODE 0`: trên tài sản hiện tại bộ mặt tiền gần như không thấy (ít lô typ 2; tòa kem có vòm ở góc 'dth' là lô DỮ LIỆU, chỉ hiện sau khi áp hook bldg + dựng lại). Bật 2 sau lần dựng có hook và xem lại ảnh.

## Sửa 2026-12-25 (staging, chưa vào web/src) <!-- facades-fix-1225 -->
- `FR_MAIN` khi tắt bộ (`MODE 0`): `if (sty > 5.5) sty = sty > 6.5 ? 0.0 : 2.0;` — trước đó mã 6/7 của lô dữ liệu rơi vào nhánh `st > 4.5` của `facade0` (tường hồi: cửa thưa tối, không trụ/gờ/vòm). Không thêm lấy mẫu atlas. Bản: `data/work/facades_fix/web/src/frenchfacade.js` (= `data/work/facades_fix/frenchfacade.fixed.js`); chép vào web/src sau khi `shoot.sh` tải sạch.

**Cập nhật: 2026-12-25 (main)**: đã ship bản sửa của agent nhà Pháp: khi MODE 0, `FR_MAIN` map mã 6 → 2 (nhà Pháp) và 7 → 0 (nhà ống) thay vì rơi vào nhánh tường hồi (`facade0` `st > 4.5`, cửa thưa tối). Kiểm: web/_shots/facades/fix/cmp_*.jpg, load_default.log sạch. MODE mặc định vẫn 0; fkit=2 thêm chi tiết nhưng biên dịch chậm hơn ~8 s.

## 2026-12-28 FR_DEPTH (frenchdepth)
- `FR_KIT = FR_DEPTH + kit`: FR_DEPTH chạy ở MỌI MODE (cả MODE 0), chỉ nhánh French: tối 16 % dưới gờ sàn kế tiếp, 8 % ngay trên gờ, 13 % cạnh trụ (đầu + mỗi 2 ô khi nb ≥ 4), 20 % dưới gờ trệt — khớp khối thật của `pipeline/frenchdepth.py`. `?fdepth=0` = bỏ (tài sản dựng trước frenchdepth không có khối → để 0).
- Bản staging: `data/work/french_1228/web/src/frenchfacade.js`; bản live cũ: `data/work/french_1228/live_bak/frenchfacade.js`. CHƯA chép vào web/src: chỉ ship cùng lần dựng lại 72 ô.
