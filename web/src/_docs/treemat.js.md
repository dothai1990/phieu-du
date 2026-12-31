# treemat.js

Cập nhật: 2026-12-19

Vật liệu cây: MeshStandardMaterial vá onBeforeCompile (transform theo instance, gió `_WIND`, dither fade, lá không lật pháp tuyến + chút xuyên sáng) + MeshDepthMaterial tương ứng cho bóng; impostorMaterial (quad quay về camera, chọn/trộn 2 khung trong 8, pháp tuyến model-space xoay theo yaw).

## Liên quan
trees.js, treeimp.js (atlas), pipeline/treegen.py (định dạng thuộc tính).

- 2026-12-18: `leafMaterial(atlas, mid)` / `barkMaterial(map, nmap, tint, mid)`: bản mid dùng luật mờ `MID_DISCARD` (vFade = t 0..2: t<1 vào từ LOD0, t>1 ra sang impostor), khóa chương trình riêng (`...Mid`).

- 2026-12-18 (D22): `windU.uTrans` + `uSunDirW`: lá xuyên sáng (khối `TRANS` thêm vào phát xạ của lá, chỉ chạy khi `uTrans > 0`); `impostorDepthMaterial(alb, quad, n)`: bóng của impostor (thẻ quay mặt về đèn + cắt theo alpha đã nướng), chỉ dùng khi `castShadow` của impostor bật (max).

## Ghi chú 2026-12-22 (sửa đốm "rây" của tán cây)
- Gốc lỗi: vật liệu mid-LOD dùng cùng luật dither với LOD0 (`noise > vFade`, vFade = t trong 0..2) nên KHÔNG bù với LOD0/impostor: ở dải chuyển còn ~50 % điểm ảnh bị bỏ -> tán si/xà cừ/phượng nhìn như cái rây, cả bóng đổ lên nhà. `MID_DISCARD` có sẵn nhưng không được dùng; nay `patch(..., {mid:true})` dùng nó.
- Pass đổ bóng (depth material, impostor depth) không dither nữa: hai LOD cùng đổ bóng nguyên vẹn.
- Lá: alpha làm nét theo `fwidth` (mip của atlas làm mờ mép thẻ), `alphaTest` 0,5 trên giá trị đã làm nét = 0,4 của texture cũ.

## 2026-12-24 (nhấp nháy cây ở xa)
- `impostorMaterial`: khi atlas có mip (`MIP` từ treeimp.js) alpha nhân thêm `1 + 0,35 × mức mip` (mức mip tính từ đạo hàm uv × cỡ atlas) để tán ở xa không mỏng dần khi mip làm mờ alpha. Khóa chương trình `treeImp8m`.

## 2026-12-24 (cây thật)
- `leafMaterial(atlas, mid, atlasN)`: có `atlasN` (atlas pháp tuyến lá, chỉ nạp ở Cao/Tối đa) → `normalMap` cường độ 0,7 trên pháp tuyến tán đã làm mượt (gân lá, lá cong). Khóa chương trình thêm `N`.
- Lá: trước khi làm nét alpha, nhân alpha `1 + 0,3 × mức mip` (tối đa mức 4; tính từ đạo hàm `vMapUv` × cỡ atlas) như `treeImp8m` → tán ở xa không thưa dần. Áp cho mọi chất lượng (vài phép tính) và cả pass bóng.

## Cờ thử bóng lá (2026-12-24)
- `?treeshcut=<0..1>`: lượt bóng của lá cắt thẳng ở alpha đó (bỏ quy tắc làm nét của lượt màu). Mặc định tắt = như cũ. Đã đo ở Đinh Tiên Hoàng: không đổi gì (tán đã phủ kín bản đồ bóng), nên chỉ giữ làm cờ thử. Xem `web/README.md` mục "Bóng cây (2026-12-24)".

## Cây nhìn gần (2026-12-25)
- Gốc 'lá như giấy': mỗi thẻ là một chùm lá ảnh nằm PHẲNG trên một mặt, cùng một màu xanh kẹo, chỉ sáng theo pháp tuyến tán làm mượt, không xuyên sáng ở Cao -> gần camera ra hình cắt dán.
- `windU.uLeafFx` (URL `?tleaf=0` = vẻ cũ, mặc định 1). Chỉ phép tính, KHÔNG thêm lấy mẫu texture:
  - `LEAF_FOLD` (vertex, cả lượt bóng): góc 1 và 3 của mỗi thẻ (`gl_VertexID % 4`) đẩy theo pháp tuyến ±0,16–0,28 m -> thẻ gập theo đường chéo 0-2, 2 mặt lá, không thêm đỉnh. Dựa vào thứ tự 4 đỉnh/thẻ của treegen `card()` (treemid giữ thứ tự).
  - `vLeafR` = pha gió ngẫu nhiên của thẻ: `LEAF_COLOR` đổi sắc (vàng ô liu..xanh lam lục), độ sáng, giảm bão hòa; độ nhám 0,6–0,85 theo chùm (chỉ khi có normal map).
  - `LEAF_NORMAL`: mặt phẳng thẻ thật (dFdx/dFdy của vViewPosition, quay về mắt) trộn 0,3 vào pháp tuyến.
  - `LEAF_TRANS` sau `lights_fragment_begin`: xuyên sáng lá mỏng theo mặt thẻ thật, dùng `directLight` (= mặt trời SAU bóng) -> lá trong bóng tán không sáng; thay khối `TRANS` cũ (Tối đa) khi uLeafFx > 0.
  - `leafRim`: mép lá (alpha thô < 0,95, chỉ gần camera) sáng hơn + xuyên sáng mạnh hơn.
  - impostor: cùng phép giảm bão hòa/sắc trung bình để chuyển LOD không lệch màu. Khóa chương trình đổi: treeLeaf2*, treeLeafDepth2*, treeImp2_*.
- Bản trong web/src = lượt a1; bản đã giảm hệ số (bão hòa 0,86, sáng 0,84+0,3, xuyên 0,7/0,6/0,3) đang ở data/work/trees_close/web/src/treemat.js, CHƯA chụp kiểm.

## 2026-12-25 (vòng b1, ĐANG LIVE trong web/src)
- `web/src/treemat.js` = bản b1: giảm hệ số so với a1 (bão hòa 0,86 thay 0,8; sáng 0,84+0,3 thay 0,8+0,4; xuyên sáng 0,7/0,6/0,3 thay 0,9/0,7/0,35; impostor cùng 0,86). Chụp high: ảnh nhìn đỡ xám/đục hơn a1, vẫn đa dạng sắc theo chùm; xuyên sáng phượng vàng-xanh nhẹ hơn. So với `?tleaf=0` lá hơi nhạt/xanh lơ (chưa chỉnh thêm). Ảnh: web/_shots/trees_close/cmp/*_high.jpg (before | a1 | b1). Bản a1 cũ lưu ở data/work/trees_close/treemat_a1.js.bak.

## 2026-12-25 (vòng b2: màu lá ấm hơn, ĐANG LIVE)
- Thêm `windU.uLeafCol` (`?tcol=0` = màu b1, mặc định 1) cạnh `uLeafFx`; chỉ đổi số trong `LEAF_COLOR` (lá gần) và dòng màu của impostor, không thêm lấy mẫu texture. b1 -> b2: bão hòa 0,86 -> 0,92; dải màu theo chùm (olive-vàng .. xanh-lục) từ (1,10/1,03/0,76 .. 0,90/1,0/1,05) thành (1,26/1,04/0,60 .. 1,12/1,0/0,72); impostor nhân (1,0/1,015/0,905) -> (1,19/1,02/0,66). Lý do: ảnh thật tán cây hue ~80-90 (vàng-lục), b1 ra hue 125-146 (xanh lơ, nhạt).
- Ảnh A/B: web/_shots/trees_close/cmp/b2_*.jpg (trái b1/p0, phải b2). Phượng nay vàng-lục gần ảnh thật; bàng/liễu trong bóng vẫn hơi xanh lơ (ánh trời xanh), chưa xử lý riêng.
- Bản b1 cũ: data/work/trees_close2/shipped_backup/src/treemat.js. Thư viện cây b2 (phượng lá kép 2 lần, atlasHi 4096, atlas normal 0,68 MB) đã chép vào web/assets/trees (bản cũ: cùng thư mục shipped_backup/trees).

## 2026-12-30 lá ở tầm giữa (mặc định tắt, chờ đo fps + selftest; `?tfol=1` bật, `?tfol=<0..1,5>` = độ mạnh)
- `FOL`: chỉ đổi shader impostor: nhiễu cụm lá ~0,6 m + 0,27 m theo mét trên thẻ: viền răng cưa + khe hở, cụm sáng / tối, pháp tuyến bẻ theo cụm, đáy tán tối hơn; tắt dần khi 1 cụm < ~3 px nên không nhấp nháy. Bóng không đổi.
- Bản thử đầu có đổi cả mid-LOD (nhiều thẻ lá hơn, bù alpha 0,16, dải LOD 1,5 m): nhìn gần như không khác mà thêm tam giác, đã bỏ.
- A/B: `data/work/t1230_tfol/ab_r1.png` (khi đó ON còn kèm phần mid-LOD).
