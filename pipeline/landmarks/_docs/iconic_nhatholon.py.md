# iconic_nhatholon.py

Cập nhật: 2026-12-29 (lm_1229c)

Mô hình tay Nhà thờ Lớn Hà Nội (node `NhaThoLon`), thay hàm `nha_tho_lon` cũ trong `iconic.py`. Chạy trong Blender; `iconic.BUILDERS['NhaThoLon']` gọi `nha_tho_lon(k, pts)` qua lambda `__import__` (không vòng import). Ảnh tham chiếu, số đo, kết quả: `data/work/lm_cathedral_1229/README.md`.

## Bản đồ
- `_mats(k)`: thêm vào `k.M` 5 vật liệu: `M_NtlStone` (đá xám vừa, Concrete034 nhuộm 0,66), `M_NtlStoneStreak` (vệt mưa đen 0,27), `M_NtlStoneLight` (mảng đá sáng 0,86), `M_NtlSidePlaster` (vữa xám sáng thân bên), `M_NtlDoor` (gỗ cửa nâu). Mái dùng `M_RoofTile` (đỏ nâu, khớp OSM `roof:colour #B28174`).
- `faces(c, t, n, hu, hd)`: 4 khung mặt (a, t, n, L) của một hộp (trước, phải, sau, trái), n hướng ra. `iconic_buudien.py` dùng lại.
- `gablet(...)`: trán tam giác nhọn trên cửa (mặt trước + 2 mặt dốc về tường).
- `streak(...)`: vệt mưa/mảng sáng = tứ giác thon nằm sát trước mặt tường (glTF ở đây không xuất màu đỉnh, nên phong hoá làm bằng lớp hình học 3 tông đá).
- `nha_tho_lon(k, pts)`: khung `axis_frame` hướng ENE (mặt chính nhìn quảng trường Nhà Chung), mặt tiền rộng W = min(cạnh, 21 m) chia 3 phần bằng nhau.
  - Thân bên: tường vữa sáng 10 m theo chân nhà OSM, cửa nhọn khung đá, trụ chống 2 bậc giữa các gian, chân tường tối; mái dốc một phía đỏ nâu.
  - Gian giữa cao (10→16,5 m, cửa nhọn đôi, trụ ốp), mái hai dốc nóc 21,5 m, hậu cung nửa bát giác có mái chóp.
  - Phần giữa mặt tiền: tường 17,3 m, trán nhọn tới 22,2 m + thánh giá, đồng hồ 19,4 m (không số, D25), hốc tượng + 2 ô nhọn, cửa hoa hồng nhỏ 11,9 m (`iconic.rose_window`), dãy ô mù trên cửa, cửa chính nhọn sâu 2 lớp + trán nhọn, 4 bậc.
  - 2 tháp vuông 7 × 7 m: thân 30 m, lan can vòm hở tới 31,5 m, 4 trụ góc bậc thang + chóp tháp nhọn 4 mặt; mỗi mặt 3 tầng cửa nhọn đôi (tầng chuông cao có lá chớp), gờ ngang 8,2 / 14,1 / 20,4 m, trụ giữa mảnh ở mặt ngoài, cửa phụ + trán nhọn ở mặt trước.
  - Phong hoá: vệt đen dưới mọi bậu cửa, vệt dài trên mặt tháp, mảng sáng, chân tường đen (seed cố định 1229).

## Liên quan
- `iconic.py` (kit `K`, `axis_frame`, `extent`, `P`, `arch`, `offset`, `edges`, `stairs`, `rose_window`, `mats`), `bl_common.py` (`mat`, `ccw`, Builder).

## Được dùng bởi
- `iconic.py` (`BUILDERS['NhaThoLon']`), qua đó `build_iconic.py`, `build_landmarks.py`.
- `iconic_buudien.py` (hàm `faces`).
- 2026-12-29 (lm_1229b B): đá ấm + cũ hơn theo ảnh gallery (xám nâu, vệt ám đen): ntl_stone 0,58 xám trung tính → (0,55, 0,51, 0,46), ntl_dark → (0,20, 0,19, 0,18), ntl_mid → (0,36, 0,34, 0,31), ntl_light → (0,76, 0,72, 0,65). Thêm `statue_square(k, F, uc, d=22)`: tượng Đức Mẹ trắng trên bệ đá bậc (~6,9 m đỉnh) giữa quảng trường trước cửa chính, lan can sắt thấp + 4 chậu bonsai góc (gọi ở cuối `nha_tho_lon`). Cây lớn hai bên sân thuộc groundgen/trees (chưa sửa).
- 2026-12-29 (lm_1229c): `statue_square`: 4 chậu bonsai nón (đọc như viên ngọc xanh) → chậu + thân ngắn + tán thẻ lá `iconic.leaf_clump`; bỏ vật liệu `M_NtlBonsai`.
