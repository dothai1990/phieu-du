# iconic.py

Cập nhật: 2026-12-30 (lm_1229c)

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

## 2026-12-29
- `BUILDERS['NhaHatLon']` và `BUILDERS['Metropole']` là lambda nạp muộn `iconic_nhahatlon.nha_hat_lon` / `iconic_metropole.metropole` (file riêng, tránh đụng agent khác). Hàm cũ `nha_hat_lon`, `metropole` còn giữ (Metropole dùng làm dự phòng khi thiếu part).

## Tách module Nhà thờ Lớn / Bưu điện (2026-12-29)
- `BUILDERS['NhaThoLon']` → `iconic_nhatholon.nha_tho_lon`, `BUILDERS['BuuDienHN']` → `iconic_buudien.buu_dien` (lambda `__import__`, không vòng import). Hàm `nha_tho_lon`/`buu_dien` cũ trong file này giữ lại nhưng không còn được gọi.

- 2026-12-29: black windows/roofs fix at the shared place: `slate`/`slate_b`/`shutter_g`/`shutter_d` now `mono=True` grey-blue slate (0.44,0.47,0.53) and green shutters; `glass` albedo 0.045->(0.12,0.17,0.23) linear (game clamps glass to a dielectric, albedo alone decides); `iron` lighter; `K.window` adds a vertical sash bar + transom (2 quads) so openings read as windows. `ubnd()`: central block raised, red band, red+gold emblem disc (no text), canopy slab, red window columns on pylon fronts (photo UBNDHaNoi/01).

- 2026-12-29 (main): slate tint 0.44/0.47/0.53 → 0.36/0.38/0.41: in game (blue sky light) roofs/domes read saturated royal blue (web/_shots/fix_1229/landmarks/cmp.jpg); real Opera/Metropole slate is dark grey with a slight blue cast.
- 2026-12-29 (main, Opus review): slate → near-neutral 0.37/0.375/0.38 and glass (0.12,0.15,0.18): 0.36/0.38/0.41 still risked navy roofs/glass.
- 2026-12-29 (lm_1229b B): BUILDERS.update thêm 6 tên HoaLo, RapCongNhan, BaoTangPhuNu, ChoHangDa, NhaHatHongHa, NhaThuyTa → `iconic_phocu.BUILDERS` (lambda lazy import); các nơi này là địa điểm gallery trước chỉ có khối tự động procedural.py.
- 2026-12-29 (lm_1229b A): BUILDERS thêm `HiltonOpera` → `iconic_hilton.hilton`, `ToaThuongTham` → `iconic_toathuongtham.toa_thuong_tham` (trước là khối procedural). `ubnd()`: khối giữa đặt đúng giữa mặt lõm phía hồ (cạnh nhìn tây có trung điểm gần tâm nhất; `front_edge` chọn nhầm đầu cánh bắc của chân nhà chữ U), cao hơn cánh 9 m, 2 dải đỏ nâu suốt chiều cao, 3 cột cửa tối, quốc huy gần đỉnh; bỏ 2 trụ cũ. `bac_bo_phu()` gọi `_bbp_grounds()`: vườn tây (2 bãi cỏ, lối giữa, 2 hàng cây lớn, hàng rào chân trắng + trụ cổng cách 36 m), mặt đông bồn cỏ hai bên bậc + cột cờ (ảnh BacBoPhu/01).
- 2026-12-29 (lm_1229b A): cây vườn Bắc Bộ Phủ = 5 cụm lá lệch, 2 màu xanh (`M_IcoLeafBig`, `M_IcoLeafBig2`); một quả cầu tròn trông như cây đồ chơi.
- 2026-12-29 (lm_1229c): thêm `leaf_mats(k)` (M_LeafCard + M_Bark, cùng tên với `bl_common.std_mats`), `leaf_clump(k, c, rad, rz, n, size, rng, tilt)`, `leaf_tree(k, p, h, r, rng)` — dùng lại ở `iconic_nhatholon`, `iconic_phocu`. `_bbp_grounds`: cây khối đa diện → cây thẻ lá; bãi cỏ `M_IcoLawn` → `M_Grass` (web `isGrassMaterial` khớp tên *grass* nên được vẽ bằng shader cỏ của game).
- 2026-12-29 (lm_1229c): leaf_tree tăng mật độ (lõi 80 thẻ cỡ 1,6 + 5 cụm 38 thẻ 1,35) — bản thưa đọc như đốm đen ở 40 m.

2026-12-30: vườn Bắc Bộ Phủ: cây dùng `M_LeafCardLit` (pháp tuyến hướng ra + lên; trước gần đen), cỏ `M_IcoLawnLush` (tên không chứa "grass" để game không phủ mảng cỏ khô vàng), khung `axis_frame` (đủ ~50 m mặt tây). `ubnd` không vỡ khi không có cạnh tây, khối giữa rộng ≤ bề rộng cạnh. `K.window`: đố ngang không lòi khỏi vòm thấp.
- 2026-12-30 (r1230_lm, vòng 5): vườn Bắc Bộ Phủ bỏ 2 hàng cây đều; rải 10 cây ngẫu nhiên cách nhau ≥ 10,5 m (seed 7), 4 cây cổ thụ 18–23 m tán 5,8–7,4 m lệch tâm. `leaf_tree(k,p,h,r,rng,trunk=None,lop=0)` thêm `trunk` (bán kính gốc) + `lop` (độ lệch tán): có trunk thì thân to, 2 cành nghiêng (cyl + Matrix), tán lệch, 6 cụm phụ to nhỏ khác nhau; mặc định giữ nguyên hình + chuỗi rng cũ. MỚI `_ubnd_court(k,pts,F,u,W)`: sân trước UBND (ảnh UBNDHaNoi/01) có hàng rào cây xén (`M_IcoHedge`) chừa lối giữa + luống thấp, 6 cây cảnh tầng (blob), hàng cờ đỏ trái khối giữa, 2 cột cờ cao phải; đặt trong chữ U (đo `dmax` mũi cánh).
