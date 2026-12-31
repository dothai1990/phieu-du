# iconic_buudien.py

Cập nhật: 2026-12-29 (dựng lại Bưu điện Hà Nội theo ảnh Commons)

Mô hình tay Bưu điện Hà Nội (khối thập niên 1970 trên Đinh Tiên Hoàng nhìn ra hồ, node `BuuDienHN`), thay hàm `buu_dien` cũ trong `iconic.py`. Chạy trong Blender; `iconic.BUILDERS['BuuDienHN']` gọi `buu_dien(k, pts)` qua lambda `__import__`. Ảnh, số đo, kết quả: `data/work/lm_cathedral_1229/README.md`.

## Bản đồ
- `_mats(k)`: `M_PdWall` (vữa trắng ngà), `M_PdFin` (lá đứng/gờ trắng), `M_PdBaseStone` (trụ tầng trệt đá nâu), `M_PdPillar` (trụ cửa đá sáng), `M_PdSignPlate` (tấm biển trơn xám nhạt, không chữ — D25), `M_PdClockFace` (mặt đồng hồ đen).
- `buu_dien(k, pts)`: mặt chính = `front_edge(pts, (-1, 0))` (cạnh dài ~82 m nhìn ra hồ).
  - Thân 19,4 m (trệt 5 m + 4 tầng × 3,6 m), lan can đặc + gờ đỉnh.
  - Mọi cạnh ≥ 2,5 m: trệt kính tối giữa trụ vuông đá nâu, tấm mái đua (mặt chính nhô 1,4 m); 4 tầng trên: dải kính theo gian ~3,4 m, gờ bậu liền mỗi tầng, lá đứng sâu 0,6 m (nhịp ô trứng).
  - Gian giữa mặt chính rộng 14 m: màn lưới ô vuông trắng (nền tối + thanh ngang/dọc) suốt 4 tầng, 2 trụ khung dày; dưới là lối vào chính có 2 trụ đá sáng + 4 bậc.
  - Đầu nam mặt chính: cổng cao 2 tầng (2 trụ, lanh tô, kính) + 3 bậc (góc Đinh Lễ, `verify`).
  - Mái: nhà tum lùi 30 × 8 × 3,2 m có dải kính, tấm biển 31 × 4,2 m trên 6 chân sắt (trơn), tháp đồng hồ vuông (thân 3,4 m, tầng đồng hồ 4 m, 4 mặt đen 3 × 3 m có 12 vạch + kim trắng, không số), cột cờ; 2 cột ăng-ten ở hai đầu. Đỉnh tháp ~34,6 m, cột cờ tới ~40 m.

## Liên quan
- `iconic.py` (kit `K`, `front_edge`, `edges`, `offset`, `P`, `arch`, `stairs`, `mats`), `iconic_nhatholon.py` (`faces`), `bl_common.py`.

## Được dùng bởi
- `iconic.py` (`BUILDERS['BuuDienHN']`), qua đó `build_iconic.py`, `build_landmarks.py`.

- 2026-12-29: clock tower rebuilt per Commons 05/27 (`_clock_tower`, `_digit`, `_bar`): 4 slim open legs + ring beams, 4.6 m light-grey frame head, dark faces with proud rim, white bar markers, bold 7-segment numerals 12/3/6/9, thick hands (ten past ten), louvred cap + mast. Penthouse behind the sign lowered 3.2 -> 2.4 m. Why: old solid dark 7 m box with 0.14 m ticks read as one black block from the lake shore.
