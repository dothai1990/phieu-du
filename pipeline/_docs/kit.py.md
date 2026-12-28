# kit.py

Cập nhật: 2026-12-19

**Mục đích**: Bộ chi tiết mặt tiền nhà ống Hà Nội (SPEC D15) cho nhà vùng chi tiết. Mỗi nhà ra 2 soup: **S** (thân, có va chạm: tường, vỏ hốc cửa hàng, sàn, lan can mái, tầng lùi) và **D** (chi tiết, ra mesh `Detail_<ô>_NoCol` không va chạm: sprite biển hiệu/cửa cuốn/cửa sắt xếp/cửa sổ/chuồng cọp/máy lạnh/chậu cây/dây phơi/mái hiên, bồn nước, mái tôn, xe máy). Hình học chỉ tạo bóng + chiều sâu; sprite (atlas) làm phần nhìn.

## Bản đồ
`R/spr/spr_side/probe/abox/tube/cyl` (helper atlas), `bwall/plain/facade_wall/_strip` (tường wallbay), `bay` (1 gian: chân cột, dầm, hốc cửa hàng sâu 0,45 m + nội thất, cửa cuốn/sắt xếp/mở, biển, biển dọc, mái hiên, các tầng trên: window/balcony/cage/shutter + máy lạnh + dây phơi + dây leo), `_upper`, `_ac`, `roof_kit` (bồn nước, máy nước nóng, tầng lùi, mái tôn), `motorbike`.
Hằng: `GH`=3,9 m tầng trệt, `UH`=3,3 m bước tầng (khớp ô `wallbay`), `OPEN_H`=2,75 m cửa hàng.

## Liên quan
- `atlas.json`/`detail_atlas.png` từ texgen.py (tên sprite: sign_0..15, vsign_0..5, shutter_0..4, gate_0..2, shop_0..3, win_0..3, cage_0..3, ac_0..3, plant_0..2, vine_0, laundry_0..2, awning_0..3, tin_0..1, tank_0, solar_0, rail_0..2, white).
- citygen.py (`gen_building` gọi `bay` / `roof_kit`; `box` dùng uv cố định cho vật liệu wallbay); wires.py (`tube`, `abox`, `motorbike`).
- Vật liệu atlas = `M_atlas` (alphaMode MASK + doubleSided, vá bằng glb_patch).

## Được dùng bởi
citygen.py, wires.py

D25 (2026-12-19): bỏ ghế đẩu/thùng hàng màu trước cửa hàng (lộ ngành nghề); biển/nội thất lấy từ atlas đã bỏ chữ (texgen.py). Cập nhật: 2026-12-19

## POI lớp mặt tiền (2026-12-23)
`bay(..., ctx={"poi": mã})`: nội dung điển hình vẽ vào `_SINK` (giữ luồng rng), rồi `class_bay` vẽ 1 glass (khung, kính ô trên, bệ, biển trơn) / 2 shutter (đóng, kéo nửa hoặc mở 1 bên + hộp cuốn) / 3 eatery (mái bạt, chồng ghế, bàn thấp, bảng đen trơn) / 4 office (kính kín, khung đều, dải trơn) / 5 hotel (cửa kính, mái sảnh, thanh giằng, biển dọc trơn) / 6 civic (tường trơn + cửa gỗ đôi), rng riêng theo vị trí gian. Không chữ, không màu thương hiệu. Cập nhật: 2026-12-23

## `bay(..., spec=None)` (2026-12-28) <!-- shopfront-1228 -->
Bộ nhà ống v1 (nhà `whole` ven hồ) nhận `spec` của `facadestyle.shop_spec`: kiểu cửa hàng (closed-shutter -> cửa cuốn, open / cafe -> mở), màu cửa cuốn / biển / bạt nhân vào sprite, `awning` / `signage` none bỏ phần đó, `signage == vertical` luôn vẽ biển dọc, ban công / cửa chớp tầng trên theo dữ liệu. Mọi lần rút rng giữ nguyên thứ tự.
