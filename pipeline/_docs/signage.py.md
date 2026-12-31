# signage.py

Cập nhật: 2026-12-23

**Mục đích**: D28 đời sống phố KHÔNG người/xe: biển hiệu chồng chất, biển dọc, bạt, chậu cây/cây bụi trước nhà và trên ban công, đặt trong `near_detail.glb` (mesh `Near_<ô>_NoCol`). Vật liệu có sẵn (`M_paint`, `M_iron`, `M_cloth`) — KHÔNG vật liệu mới. Theo D25: không chữ đọc được, màu trung tính xỉn (`mute`), mỗi biển một màu đơn, không cặp màu giống thương hiệu. Nét "dấu" chỉ là dải viền tối/sáng, 0-2 mảng mờ hình thoi, vệt ố chảy; tương phản <= ~14 %.

## Bản đồ
- `set_roads(roads)` (build_city gọi): nửa bề rộng lòng đường theo tên phố (`HALF`, mặc định 3,3 m) để biết bề rộng vỉa hè trước tường.
- `board` (hộp biển: mặt trước + mặt trên + 2 đầu, có độ dày, xoay `yaw`), `marks`, `rim` (khung gỉ 1 quad), `brackets`.
- `sign_stack(N, f, ua, ub, gh, clamp, rs, col_set)`: 1-5 biển chồng lớp trên một đoạn mặt tiền: biển chính rộng, biển 2 cao/thấp hơn lệch bên (có thể tràn 0,25 m sang nhà bên), biển ngang tầng 1 (<= gh+0,95), biển nhỏ treo dây xích, biển chéo 11-19 độ.
- `blade` (biển dọc dựng vuông góc tường, cao 1,0-2,3 m, ra phố 0,5-1,1 m, đáy >= 2,35 m, tay đỡ sắt), `tarp` (bạt dốc, võng giữa, có/không cột), `flap` (bạt rủ thẳng từ biển).
- `plant` (chậu / chậu cây cao có thân / hộp trồng cây 3 bụi), `pavement_plants`, `balcony_plants` (2-3 chậu nhỏ + dây leo thả qua lan can).
- `edge_life(N, lot, e, f, runs, oq, clamp_top, rg, rs, awn_done)`: toàn bộ cho MỘT tường mặt phố. `oq` = 1,0 ở phố cổ (y>250 m), 0,55 nơi khác. Tầng lấn/hộp ban công kín (`clamp_top`): biển không lên quá `gh-0,1`. Chậu chỉ khi vỉa hè (khoảng cách tới tim đường − nửa bề rộng đường) >= 1,15 m.

## Liên quan
neardetail.py (`lot_detail` gọi `edge_life` + `balcony_plants`; rng riêng `random.Random(seed*1000+7001+17*i)` → không xê dịch luồng `rng`/`rw` cửa sổ), prim.py (`wquad/squad/hquad/strip/cyl/dome`), groundgen.ROADS, build_city.py (`SG.set_roads`), preview_d28.py.

## Được dùng bởi
neardetail.py, build_city.py, preview_d28.py

## Ghi chú
- Ngân sách (D28, số cuối): biển ~140k tam giác, biển dọc ~62k, chậu vỉa hè ~45k, chậu ban công ~25k, bạt ~11k; near_detail.glb 29,89 MB / 3,125M tam giác (giới hạn 30 MB, dư ~0,1 MB). Màu đỉnh làm tròn 32 mức/kênh (`qcolors`); biển mỏng < 7,5 cm bỏ mặt đầu. Bù bằng cách gọn lại `awning` (sọc 0,52 m), `slab_balcony`/`fr_balcony` (con tiện 0,42/0,24 m, tay vịn 2 mặt), `cage` (thanh dọc 0,42 m, 1 thanh ngang, bỏ thanh biên hông), `pier_strips` + quoin nhà Pháp (chỉ mặt trước), `garment` (3 cột), `blade_sign` cũ bỏ (thay bằng biển dọc mới).
- Không dựng bản "xa" trong city.glb: near_detail hiện ở 90-230 m (tùy chất lượng), xa hơn biển chỉ vài pixel; bản phẳng trùng vị trí sẽ chồng/z-fight với near. Dải biển vẽ trong shader mặt tiền (web) vẫn ở đó phía sau biển 3D.

Tương phản: biển lấy từ `BOARD` (12 màu xỉn); trên ảnh Eevee hơi nhạt so với tường — muốn nổi hơn thì thêm màu đậm vào `BOARD` (không đổi tam giác, nhưng kiểm lại dung lượng near).

**2026-12-21 (độ tương phản biển)**: `BOARD` đổi sang tông tối/cũ, tách khỏi tường nhạt: xanh lá xám đậm, xanh navy xám, nâu gỉ, gỗ tối, than, xám mạ kẽm + vài màu trắng ngà (vẫn không chữ, không cặp đỏ/trắng/xanh). `marks`: viền dưới đậm hơn (0,7-0,84 hoặc 1,18), thêm dải mép trên cũ (60%). Độ sáng mỗi biển 0,86-1,08. Cập nhật: 2026-12-21

**2026-12-21 (sửa review Opus)**: chậu cây vỉa hè chỉ khi `rg.nearest` thấy đường có tên trong 18 m (trước: q=None hay đường không tên dùng chung `HALF[None]`/3,3 m). `set_roads` bỏ đường không tên. Cập nhật: 2026-12-21

## POI lớp mặt tiền (2026-12-23)
`class_front(N, f, ua, ub, gh, clamp_top, rp, pc, H)` + `mullions`, `stool_stack`, bảng `ALU/GLASS_C/PLASTIC/NEUTRAL`; `_edge_life`: civic → không biển/bạt; lớp khác (nhà ống/tập thể) gọi `class_front` (rng `seed*1000+6007+17*i`), glass/office/hotel bỏ biển chồng/bạt/vải rủ, shutter/eatery giữ. Liên quan thêm: poi_facade.py. Cập nhật: 2026-12-23

## Đồ vật thật (2026-12-23)
`sign_stack.put`: khung viền thật nổi trước mặt biển (`propmodels.sign_frame`, thay tấm rim phẳng phía sau) + giá chữ L có thanh chống (`sign_brackets`); biển xoay (yaw) giữ kiểu cũ. `blade`: tay sắt có tiết diện + 2 bản mã. `pot`: chậu có miệng cuộn + đất. `tarp`: cột tròn có đế. `class_front` lớp 2 (cửa cuốn): `propmodels.shutter_hood` (hộp cuốn mặt cong, ray dẫn 2 bên, thanh đáy). Số lần rút rng không đổi (màu khung vẫn rút trước tấm biển). `ND_OLD_PROPS=1` = bản cũ. Không chữ (D25).

## Cửa hàng mở, biển màu, biển dọc (2026-12-28) <!-- shopfront-1228 -->
- `BOARD` nay là bảng sơn thật phố cổ (đỏ, vàng, xanh dương, trắng, xanh lá, cam; D25 vẫn giữ: không chữ). Màu chính lấy `spec["sign_colour"]` nếu có; cả cụm biển cùng tông.
- `marks()` bỏ khối thoi mờ: viết lại thành khối màu (khung viền, ô logo vuông + vạch, hai vạch trên dưới, nửa tương phản) bằng `contrast()`; không hình giống chữ.
- `sign_stack(..., kind)`: board (như cũ), lightbox (hộp dày 0,17 m, mặt kem viền màu), vertical (mảnh bảng nhỏ + biển dọc 2-3 m qua `blade(accent=True)` có ô màu tương phản hai mặt).
- `edge_life` đọc `facadestyle.shop_spec`: tầng trệt `open-goods` -> `shopgoods.open_goods`, `closed-shutter` -> `shopgoods.closed_shutter`, `cafe` / `office` -> `class_front` 3 / 4 (lớp POI vẫn đi đường cũ). rng hàng hoá riêng `seed*1000+8101+17*i`.
- `walk_of(e, rg)`: bề rộng vỉa hè trước mặt tường; bạt (tarp) và mái hiên không dài hơn vỉa hè - 0,3 m.
- Tarp: thêm bạt màu (xanh, đỏ, vàng, xanh lá, cam) vào `CANVAS`; `awning_colour` ghi đè.
- 2026-12-29: `set_roads` → `HALF[tên phố]` = `road_w(r)/2` lớn nhất (groundgen D32) thay vì theo hạng.

- 2026-12-30 BIỂN CŨ + CHẬU LÁ THẬT (thay mô tả "màu đơn / nét dấu" và chậu vòm ở trên): `BOARD` bạc màu nhiều sắc, `fade()` làm cũ cả màu dữ liệu; mỗi biển = hộp màu khung (`TRIM`) + `dress` (mặt in lùi mép, đỉnh đỉnh bạc/chân bẩn, vệt chảy) + `marks`/`chips` (hàng mảng nhỏ vô nghĩa, logo thoi, dải chân; không phải chữ); khung có gờ che mưa; lightbox ngẫu nhiên 14 %; biển dọc có cột mảng dọc; giá đỡ `struts` (8 tam giác). Cây: `leaves` (tán lá thoi 2 tam giác + lõi tối), `blades` (lá dài), thùng xốp; bỏ `foliage`. Mỗi biển có rng riêng `dr` (một `getrandbits` từ luồng bố cục). Near 4 ô phố cổ -1,2 % tam giác.
