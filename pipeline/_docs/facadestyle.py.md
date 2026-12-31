# facadestyle.py

Cập nhật: 2026-12-24

**Mục đích**: cho `bldg.py` kiểu nhà thật từng lô từ `data/raw/facades/<region>.json`: kiểu hình khối, màu tường, bộ mặt tiền shader (mã 6 Pháp / 7 nhà ống hiện đại trong `_BA.y`), seed khớp luật dãy vòm, và gờ/trụ nổi thật cho nhà Pháp. Thiếu file hoặc `FACADES=0` = không đổi gì. Bỏ qua mọi nhà trong `data/raw/landmarks/inventory.json`.

## Bản đồ
- `db()/ref(bid)`: bản ghi (độ tin kiểu ≥ 0,3), bỏ nhà biểu tượng.
- `style_typ(b, typ)`: kiểu → T_FR / T_TUBE / T_TT / T_OLD / T_MOD; "tập thể" ≤ 3 tầng → T_OLD.
- `lot_colour(b)`: màu (OSM hoặc bảng màu kiểu).
- `finish_lot(lot)`: `lot["fkit"]` 1/2 (chỉ khi typ vẫn là T_FR/T_TUBE); nhà Pháp có tầng trệt "arcade" → `fit_seed` chọn seed lưới 1/256 gần nhất có `fract(seed*0.731) < 0.4` (float32 như GPU), không dùng rng của bldg.
- `shader_typ(lot, kind)`: kind 0/1 của lô kit → 6/7; còn lại typ cũ.
- `french_trim(S, lot, edges, zlo, zhi)`: hộp K_TRIM: gờ tầng trệt (gh 4,5 − 0,34 → 4,5, nhô 0,22 m), gờ tầng (0,2 m, nhô 8 cm) ở mỗi sàn trên, trụ 2 đầu (0,55 m) + trụ mỗi 2 gian khi ≥ 4 gian (đúng nhịp shader), chỉ trên đoạn tường hở (`segs`).

## Móc (CHƯA áp)
`data/work/facades/hooks.diff`: import, `style_typ` sau `typology`, `lot_colour` vào `cmap`, `finish_lot` sau `lots.append`, `shader_typ` trong `ex` của `lot_walls`, `french_trim` cuối `lot_walls`, GEN_FILES thêm file + dữ liệu. Thử không cần Blender: `FACADES=0|1 NONEAR=1 PYTHONHASHSEED=0 python data/work/facades/smoke_fs.py data/work/massing/ha-noi/tiles/0_-3`.

## Liên quan
pipeline/facade_ref.py, pipeline/bldg.py (`make_lots`, `lot_walls`), web/src/frenchfacade.js (giải mã 6/7, luật vòm), pipeline/wlayout.py (nhịp cửa giữ nguyên).

## Được dùng bởi
(chưa: chờ main áp móc vào bldg.py) · data/work/facades/smoke_fs.py

## Chung mọi vùng (2026-12-24 18:40) <!-- facades-r2 -->
- Vùng: `FACADE_REGION` hoặc vùng bldg đã nhận qua `bldg.use_poi()` (`bldg.POI_REGION`), mặc định ha-noi. `data_files()` = file dữ liệu (cho khoá cache).
- Bộ theo nước: đọc `meta.kits` của file dữ liệu (tên bộ `french` → 1 / typ 6, `tube` → 2 / typ 7; file cũ không có `meta.kits` = bộ Hà Nội). Bỏ qua công trình trong kiểm kê chung + kiểm kê của vùng.
- Hook bldg.py: data/work/facades/apply_hooks.py (vá đúng chữ, kiểm mốc, chạy lại không vá 2 lần; `--check`, `--out DIR`, `--apply`), sinh lại data/work/facades/hooks.diff theo bldg.py hiện tại (6 chỗ bldg.py + GEN_FILES build_city.py). Thử: `PYTHONHASHSEED=0 python data/work/facades/smoke_hooks.py` (2 ô 0_-3, -1_-3: FACADES=0 giống hệt bản chưa vá, FACADES=1 tất định; PASS 2026-12-24, log data/work/facades/smoke_hooks.log).

## Sửa 2026-12-25: nhà thật ra khỏi bộ 'nhà ống ven hồ' <!-- facades-fix-1225 -->
- `keep_detail(b)` (mới): nhà vùng chi tiết ven hồ (`b["detail"]`, zone.py) có dữ liệu với kiểu KHÔNG thuộc `KIT_DETAIL` (`tube_shop`, `old_house`) → trả False → bldg.make_lots coi là lô thường (`whole=False`): đi qua `style_typ` / `lot_colour` / `finish_lot` / `shader_typ` 6/7 / `french_trim` như mọi lô. Không dữ liệu hoặc `FACADES=0` → True (như cũ).
- Lý do: bộ v1 `citygen.gen_building` + `kit.bay` vẽ MỌI nhà ven hồ thành nhà ống (màu `pick_tint`, chớp xanh, cục điều hòa, chuồng cọp) và bỏ qua mọi móc; nhà Pháp di sản w704153626 (góc 'dth', french_office 0,7, dãy vòm) ra khối xanh 'tập thể'. Vùng Hà Nội: 30/167 nhà chi tiết đổi (french_shophouse 15, french_office 6, modern_lowrise 8, temple 1); 137 tube_shop giữ bộ v1.

## Trường cửa hàng / biển / ban công, 2026-12-28 <!-- shopfront-1228 -->
- Schema đầy đủ + mặc định + cách điền từ ảnh: `data/work/shops_1228/README.md`.
- API mới: `field(bid, key)` (đọc + kiểm trường tuỳ chọn: `ENUM` cho balcony / shutter / awning / signage / shop, `COLOUR_KEYS` shutter_colour / awning_colour / sign_colour dạng #RRGGBB), `shop_spec(lot, street, oq)` (kết quả cache ở `lot["_fs"]`: balcony, shutter, shutter_colour, awning, awning_colour, signage, sign_colour, shop, goods, hot, explicit), `goods_for(street, rng)` (bảng "Hàng X" -> loại hàng), `honour_levels(b)` (levels có nguồn ảnh / khảo sát, conf >= 0.5, không phải `osm:*`, thay chiều cao ĐOÁN của mọi kiểu nhà; gọi ở đầu vòng `bldg.make_lots`).
- Không biết = mặc định theo kiểu nhà, rng riêng seed `id*977 + seed*256*31 + 5`: shop / awning / signage / goods luôn có giá trị; balcony / shutter / màu = None (giữ quy tắc `fvar` + bảng màu của renderer).
- Người dùng: `signage.edge_life` (shop, biển, tarp), `neardetail.lot_detail` (mái hiên, ban công, cửa chớp), `citygen.gen_building` + `kit.bay` (nhà `whole` ven hồ).
- Lỗi đã sửa cùng đợt: nhà `whole` mất màu dữ liệu (`cmap = None if whole`), xem bldg.py.md.
- 2026-12-30: thêm `oq_age(rgb)` (màu nhà phố cổ: tối + xám + ấm hơn), dùng ở `bldg.make_lots`, `citygen.gen_building`.
