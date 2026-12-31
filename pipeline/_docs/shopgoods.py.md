# shopgoods.py (2026-12-28)
Nội thất cửa hàng cho lớp near-detail: thay dải tối trống bằng tường sau sáng + hàng hoá, KHÔNG texture, KHÔNG chữ (D25). Chỉ đỉnh màu trên vật liệu `paint` / `cloth` / `iron` / `glass`. Mọi thứ đứng TRƯỚC mặt tường (w >= 0.035) vì shader vẽ ô cửa là dải tối.
- `open_goods(N, f, ua, ub, top, rs, goods, walk, hot)`: `backdrop` (tường sau sáng, trần đèn, sàn), rồi theo loại hàng: clothes / souvenir = giá treo (`rack`) + kệ gấp; fabric = hàng cuộn (`rolls`) + kệ; còn lại = hai kệ (`shelf_unit`) đầy khối màu, quầy kính giữa cho jewel / paper; `goods_table` sát vỉa hè khi `hot` và vỉa hè >= 1,35 m.
- `closed_shutter(N, f, ua, ub, top, rs, col)`: cửa cuốn nan ngang xen sắc độ, thanh đáy, ô màu trơn, hộp cuốn `PM.shutter_hood`.
- Bảng màu: SILK, CARTON, PLASTIC, FOOD, PAPER, JEWEL (`PALS`). Ngân sách ~120-260 tam giác / cửa hàng mở.
- Gọi từ: `signage._edge_life`. Dùng: `prim`, `propmodels`. Loại hàng chọn ở `facadestyle.goods_for` (theo tên phố).
- Trong `GEN_FILES` của build_city.py.
- 2026-12-30: bảng màu hàng bạc bớt (`_fade`), quần áo treo thành hình áo (vai hẹp, gấu rộng, chân sẫm), nan cửa cuốn bẩn dần về chân.
