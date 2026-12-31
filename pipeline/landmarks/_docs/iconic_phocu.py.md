# iconic_phocu.py

Cập nhật: 2026-12-29 (lm_1229c)

Mô hình tay cho 6 địa điểm trong gallery ảnh mà trước đây `procedural.py` dựng khối chung chung (lưới cửa đen, không giống ảnh). Chạy trong Blender; `iconic.py` thêm 6 tên vào `BUILDERS` bằng lambda `__import__('iconic_phocu').BUILDERS[n]` (nên `procedural.py` tự bỏ qua vì tên đã ở `iconic.NODES`). Ảnh tham chiếu: `web/assets/places/<id>/`; ghi chú đo: `docs/research/landmarks.md` mục "Nhóm B (2026-12-29)". D25: không chữ (biển/băng chữ đều trơn).

## Bản đồ
- `_mats(k)`: `M_PcRubble`/`M_PcRubbleDark` (đá hộc Hỏa Lò), `M_PcBandBlack` (băng đen quanh cổng vòm, lối vào kính tối), `M_PcGlassTeal` (kính xanh ngọc Rạp CN), `M_PcCanopyGreen` (mái hiên cong xanh), `M_PcConcrete` (bê tông xám Hàng Da), `M_PcPane_*` (5 màu ô kính Bảo tàng Phụ nữ). `nha_hat_hong_ha` thêm `M_PcCreamYellow`.
- `_front(I, F, u, wu, dp)`: khung mặt trước của một khối nhô `dp` trước cạnh F (u = 0 ở mép trái khối).
- Mặt chính = `I.front_edge(pts, hướng)` theo phía đường/hồ thấy trong ảnh gallery (hướng theo mét footprint: +x đông, +y bắc):
  - `hoa_lo`: (0,96, −0,28) phố Hỏa Lò. Thân vàng 2 tầng chớp xanh, mái ngói hông; khối cổng 15 m nhô 1 m: 2 mảng đá hộc (+26 viên đậm/nhạt mỗi mảng), 4 trụ kem, cổng vòm đen dưới băng đen cong, gờ + tầng attic.
  - `rap_cong_nhan`: (0,33, 0,94) phố Tràng Tiền. Thân kem 5 tầng (trệt cuốn), trụ áp, lan can; gian giữa ≤ 11 m: khung sáng + tường kính xanh ngọc có ô quạt bán nguyệt (5 nan), đố dọc/ngang, lối vào tối, mái hiên cong xanh (5 tấm theo cung).
  - `bao_tang_phu_nu`: (−0,29, −0,96) phía Lý Thường Kiệt (`verify` hướng). Khối trắng 5 tầng; gian tháp giữa 12 m nhô 1,2 m cao hơn 3 m: lưới 5 × 6 ô kính màu (ngẫu nhiên cố định seed 36), mái sảnh phẳng trên 2 cột tròn, 4 bậc.
  - `cho_hang_da`: (0,93, 0,36) phía Đường Thành/Hàng Điếu. Bê tông xám, trệt trụ + kính, 2 tầng lá đứng; tấm mái đua đen lớn nhô 4,8 m ở ~H−3,6 m, băng đỏ trơn mặt trước, lối vào tối, 2 tấm băng rôn trắng trơn, 6 bậc rộng.
  - `nha_hat_hong_ha`: (−0,91, −0,42) Đường Thành. Vữa kem vàng, trệt cửa cuốn, tầng trên cửa cuốn cao, trụ áp, lan can; gian giữa 12 m nhô 0,7 m: 3 gian cửa cuốn 2 tầng, gờ, trán cong (nửa elip 2,4 m) có ô tròn trơn, cột cờ + lá cờ đỏ trơn.
  - `nha_thuy_ta`: hướng hồ (0,9, −0,42). Dải cong 2 tầng kem (trệt cuốn, tầng trên chớp xanh), mái ngói hông thấp; mỗi cạnh nhìn ra hồ: sàn hiên đá nhô 3,6 m sát mặt nước + lan can, ban công tầng 2.
- Tam giác (dry-run `data/work/lm_1229b/B/dryrun.py`, ước lượng): Hỏa Lò ~8,3k, Rạp CN ~11,2k, Phụ nữ ~9,5k, Hàng Da ~3k, Hồng Hà ~7,9k, Thủy Tạ ~3,5k.

## Liên quan
- `iconic.py` (kit `K`: `obox`, `panel`, `window`; `facade`, `front_edge`, `edges`, `P`, `arch`, `stairs`, `mats`), `bl_common.py` (`mat`, `Builder.cyl`).

## Được dùng bởi
- `iconic.py` (`BUILDERS` 'HoaLo', 'RapCongNhan', 'BaoTangPhuNu', 'ChoHangDa', 'NhaHatHongHa', 'NhaThuyTa'), qua đó `build_iconic.py`, `build_landmarks.py`.

## Lịch sử
- 2026-12-29: tạo mới (lm_1229b B); trước đó 6 nơi này do `procedural.py` dựng (HINTS), điểm giống ảnh 2–4/10.
- 2026-12-29 (lm_1229c): (1) LỖI CHÌM MẢNG: khối nhô là obox sâu dp+0,2 nên mặt thật ở dp+0,1, `_front` cũ đặt khung ở dp → mọi panel < 0,1 m bị vùi trong khối (đá hộc + cổng Hỏa Lò, kính xanh Rạp CN, ô màu BT Phụ nữ). `_front` nay ở dp+0,1. (2) `bao_tang_phu_nu` dựng lại theo ảnh gallery 01: dùng chân nhà OSM w704147279 chữ L (`PTN_RING`), không dùng đường viền khu w704147278 (gồm cả sân → tấm xám khổng lồ). Mặt chính = mặt nam khối bắc, lùi sau sân (đã xác nhận: GPS máy ảnh nằm trong sân) — bỏ `verify` hướng. Mái sảnh phẳng 2 cột tròn + 10 bậc, 2 dải kính đứng, ô kính màu hẹp 2 hàng, lan can, cây leo/chậu cây, mái đỏ, cánh tây trệt viền hồng, tường rào + cổng phía Lý Thường Kiệt.
- 2026-12-29 (lm_1229c): chân nhà BT Phụ nữ nới ra 0,18 m để che bản sao nhà tự động của ô thành phố (nghi z-fight mảng be trên cánh tây).
- 2026-12-30 (r1230_lm, vòng 5): Chợ Hàng Da mặt trước thành khối riêng: trụ đá granit vàng nâu `M_PcGraniteTan`, kính trưng bày hồng `M_PcShowPink`, băng đỏ trơn 4,8–6,9 m, khung cửa vòm đỏ, tấm mái đua mỏng đen ở 7,6 m, tường kính + đố `M_PcMullion` phía trên; bậc bắt đầu ở mặt khối. Hồng Hà: 3 tầng (4,8 cuốn + 4,6 cuốn cao + 3,4 chữ nhật), mái hiên ngói đỏ dốc 2 bên gian giữa. Thủy Tạ: mặt hồ thành hiên tầng 2 sâu 2,2 m có cột mảnh, lan can con tiện, mái đua ngói che hiên.
