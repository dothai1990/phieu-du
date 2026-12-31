# propmodels.py

Cập nhật: 2026-12-23

**Mục đích**: mô hình đồ vật thật (vòng "nhìn gần không giả"). Đồ trên mái cho `rooftop.LIB` → `props.glb` (node `Prop_<t>`, web instancing): `tank_steel` bồn inox đứng có gân, chân sắt hộp + giằng chéo, van + ống ra/ống vào; `tank_blue` bồn nhựa xanh có rãnh, nắp đen, bệ gạch; `solar` máy nước nóng 15 ống chân không + khung nhôm; `antenna` cột + 3 dây néo + Yagi (9 thanh, dipole, phản xạ) + chữ thập VHF + dây cáp; `dish` chảo parabol có mép cuộn, tay đỡ, LNB; `tarp` bạt phủ đống võng theo lưới + dây + gạch + lốp; `plants` thùng xốp rau, chậu men, chậu đất nung lá dài, chậu đen; `laundry` cột ống kẽm + dây võng + quần áo có nếp; `ac_roof` cục nóng trên 2 thanh sắt; `shed` phòng nhỏ có mái tôn sóng, cửa sắt, cửa sổ song.
Đồ gắn tường (near detail, gộp theo ô): `ac_body`/`ac_wall` (lod 1 dưới 6,8 m, lod 0 ở trên), `sign_frame`, `sign_brackets`, `shutter_hood` (hộp cuốn mặt cong + ray dẫn + thanh đáy), `beam`, `blob`, `leaf_fan`.

## Bản đồ
Hằng màu → hàm phụ (beam, blob, leaf_fan) → đồ trên mái → đồ mặt tiền.

## Liên quan
propgeo.py, citygen.Soup, prim.py.

## Được dùng bởi
rooftop.py (`LIB`), neardetail.py (`ac_unit`, `blade_sign`), signage.py (`sign_stack`, `blade`, `class_front` lớp 2), preview_props.py.

## Ghi chú
Không gọi rng: đồ trên mái cố định theo loại; đồ mặt tiền nhận số từ hàm gọi nên luồng rng của nhà không đổi. Số tam giác: tank 1150, tank2 1158, solar 996, antenna 390, dish 484, tarp 420, plant 700, laundry 312, ac 397, box 330; AC tường 259 (lod1) / 46 (lod0).
- 2026-12-30: prop `plants` (sân thượng): bụi chậu men + 2 chậu đen dùng tán lá `signage.leaves` (import trễ, rng cố định) thay vòm `blob`; có hiệu lực khi dựng lại `props.glb`.
