# iconic.py

Cập nhật: 2026-12-25 (vòng 3 công trình: LOD, texture nhỏ, 4 mô hình điểm)

Dựng tay (theo ảnh thật) 12 công trình ưu tiên 1 của Hà Nội từ chân nhà OSM (`data/raw/landmarks/iconic_osm.json`). Chạy trong Blender, được `build_iconic.py` và `build_landmarks.py` gọi. Mỗi công trình = 1 `Builder`, node gốc = tên trong `inventory.json`.

## Bản đồ
- `mats()`: vật liệu PBR `M_Ico*` (vàng Pháp, kem, trắng, gờ, đá, đá cẩm thạch, đá nhà thờ tối, ngói đá đen `M_IcoSlate`/nâu, cửa chớp xanh/đen, kính, sắt, mặt đồng hồ) — texture ambientCG nhuộm, 512 px.
- Hình 2D: `clean` (bỏ điểm trùng/thẳng hàng, CCW), `offset` (lệch có miter), `edges` (khung cạnh a,t,n,L; n hướng ra), `front_edge` (cạnh dài nhất nhìn về hướng cho trước), `axis_frame` (khung theo trục chính, dùng cho nhà thờ có chân nhà khía), `extent`, `P` (điểm trong khung cạnh), `arch` (chữ nhật / vòm tròn / vòm nhọn).
- `K`: bộ kit trên 1 Builder: `obox` (hộp theo khung cạnh), `tent` (mái tam giác nhỏ), `panel` (mặt phẳng theo đường viền), `window` (kính + khung nổi + bậu + đá đỉnh vòm + cửa chớp).
- `facade(k, pts, spec)`: tường, chân đá, gờ tầng, cửa theo kiểu tầng (`rect`, `arch`, `tall_arch`, `pointed`, `arcade`, `fin` dải kính giữa lá đứng, `pillar` hàng trụ vuông), trụ áp tường, phào mái, mái (`mansard` + cửa mái / `flat` + lan can đặc hoặc con tiện). Trả về (H tường, đỉnh).
- Chi tiết chung: `dome`, `sq_dome` (vòm vuông đá đen), `columns` (cột đôi/đơn), `stairs`, `pavilion` (khối nhô có cửa riêng).
- Từng nhà: `nha_hat_lon` (vòm giữa + 2 vòm góc, cột đôi, bậc, tháp sân khấu), `nha_tho_lon` (gian giữa mái dốc, 2 tháp chuông 31,5 m có răng cưa + chóp góc, cửa hoa hồng, 3 cửa nhọn), `buu_dien` (lá đứng trắng, tháp đồng hồ không số — D25), `trang_tien_plaza` (cột khổng lồ, vòm tròn góc), `ubnd` (2 trụ đá cẩm thạch, dải đỏ nâu, đĩa vàng), `ngan_hang` (hàng trụ, tháp tròn góc bậc thang), `bac_bo_phu`, `metropole` (4 khối, mái hiên sắt kính), `thap_hoa_phong` (3 tầng thu nhỏ), `den_ba_kieu` (mái cong 2 tầng), `toa_an` (cột + trán tam giác + vòm), `buu_dien_le_thach`.
- `BUILDERS`, `MULTI` (nhà nhận mọi vòng), `NODES`, `build_all(only)`.
- Hướng mặt chính đoán theo phố (ghi `verify` trong code): Nhà Hát Lớn nhìn WNW, Tòa án nhìn Bắc, Bưu điện Lê Thạch nhìn Bắc.

## Liên quan
- `bl_common.py` (Builder, mat, round/pointed_arch, ccw), `iconic_inventory.py` (chân nhà).

## Được dùng bởi
- `build_iconic.py`, `build_landmarks.py`, `procedural.py` (dùng lại kit `facade`, `dome`, `mats`).
## Vòng sửa 2 (2026-12-24)
- `facade` mansard dùng `geom2d.safe_inset` (không lật mái trên chân nhà lõm), mái thấp lại khi phải thu ít.
- `box_faces(c, t, wu, wd)`: 4 khung mặt của một hộp định hướng.
- `rose_window`: cửa hoa hồng Nhà thờ Lớn có vành đá, 12 nan, vòng trong, 12 lỗ tròn, tâm (thay đĩa kính trơn).
- 4 nhà có ảnh mới (refs.json): `thap_hoa_phong` (bệ gạch cũ 4,3 m, cửa vòm xuyên đông–tây, lan can + trụ góc có thú đá, 2 tầng vữa hồng đất, búp sen), `den_ba_kieu` (trụ/tường vữa xám, 3 ô sơn đỏ + song vàng, diềm vàng, mái ngói rêu thấp, 2 trụ cổng cao; mặt quay ra hồ = tây), `toa_an` (nhà MỚI: đá vôi kem, 5 tầng, cột khổng lồ 2 tầng, lầu tròn có hàng cột mở + vòm thấp ở mặt bắc, 2 khối mansard xanh xám hai đầu), `buu_dien_le_thach` (vữa kem nhạt, vòm cuốn, chớp xanh sẫm, ô lan can dưới cửa tầng 2).
- Metropole: chớp cửa xanh lá (`shutter_g`) như ảnh.

## Điểm OSM (vòng 3, 2026-12-25)
- `BUILDERS.update(iconic_points.BUILDERS)`: thêm `LyThaiToStatue`, `LeThaiToMonument`, `Nha48HangNgang`, `ChuaLyTrieu` (xem `_docs/iconic_points.py.md`).
- `build_all`: `pt` = điểm OSM của mục (vòng 1 điểm trong `iconic_osm.json`); không có chân nhà mà có `IP.SYNTH` → dùng chân nhà giả; `k.pt` = điểm theo tọa độ cục bộ (None nếu không có).
