# treegen_tex.py

Cập nhật: 2026-12-19

**Mục đích**: vẽ bằng PIL atlas lá/hoa/rễ 2048x2048 (4x4 ô 512, kích thước thật mỗi ô trong TILES), nền trong suốt mang màu lá trung bình.

## Liên quan
treegen.py (tile_uv). **Được dùng bởi** treegen.py.

## 2026-12-24 (lá từ ảnh thật, CHƯA đưa vào web)
- `draw_all()` nay trả `(atlas màu RGBA, atlas pháp tuyến RGB)`. Ô lá (`PHOTO`: liễu, lộc vừng, si, sấu, xà cừ, phượng x2, bàng, sưa, bằng lăng) ghép từ lá cắt trong ảnh ambientCG LeafSet (CC0): màu = xanh của loài x độ sáng chi tiết của ảnh (gân, bóng), pháp tuyến NormalGL xoay theo lá + nghiêng ngẫu nhiên từng lá, bóng mềm của lá trên đè lá dưới, màu loang ra vùng trong suốt (mip không viền đen).
- Bố cục mới (`TILES` có thể chiếm nhiều ô: `lieu_strand` 1x2 ô), cỡ thẻ ~0,72 lần cũ; `tile_uv` đọc nhịp ô. Hoa + rễ si vẫn vẽ tay (`draw_procedural`).
- Bộ lá: liễu 013, si/lộc vừng/xà cừ/bằng lăng 022, sấu 018+022, bàng 022+009, sưa 024, phượng 019 (lá kim dạng lông chim, thay cho lá kép lông chim 2 lần). Cắt lá: nhãn liên thông trên mặt nạ 256 px (`_label`), trục chính PCA, đầu cuống = đầu hẹp hơn.

## 2026-12-25
- `T` đọc từ env `TREEGEN_T` (mặc định 512). Mọi nét vẽ tính theo mét × T nên 1024 chỉ làm tăng độ phân giải (atlas 4096).

## 2026-12-25 (phượng lá kép 2 lần, lá chét ~1 cm)
- Gốc lỗi: bố cục `frond` dán lá cắt từ ảnh LeafSet019 (mỗi lá 10-19 cm) làm "lá chét" -> thẻ phượng gần camera là các sao/khối vuông; thật ra lá chét ~1 cm trên lá kép 2 lần.
- `PHOTO["phuong_leaf"/"phuong_leaf2"]` nay là bố cục `bipinnate` (L0 = 0,013 m = chiều dài lá chét): 10 lá/thẻ (cuống chính dài 0,6-0,8 R, rải trên thẻ, hướng ra ngoài, tự co lại để không cụt ở mép thẻ), mỗi cuống ~16-20 cặp nhánh cấp 2 (dài 5-14 cm), mỗi nhánh 8-18 cặp lá chét. Lá chét KHÔNG cắt từ ảnh: `_leaflet_cuts()` vẽ 3 mẫu hình thuôn dài (rộng/dài 0,3-0,4, gân giữa tối, mép tối hơn, pháp tuyến phồng ra khỏi gân) rồi `PTile.leaf` dán như lá thường (màu loài x chi tiết sáng tối, bóng đổ nhẹ).
- Ở T=1024 lá chét = ~10 x 4 px (788 px/m); ở T=512 chỉ ~5 x 2 px nên bố cục này chỉ đáng dùng với atlas 4096. ~35 s/ô ở T=1024 (2 ô phượng).
- Bố cục `frond` cũ vẫn còn trong mã nhưng không còn ô nào dùng. Vì rng dùng chung theo thứ tự `PHOTO`, các ô sau phượng (bàng, sưa, bằng lăng) ra khác mẫu so với atlas cũ (cùng kiểu).
