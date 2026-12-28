# wlayout.py

Cập nhật: 2026-12-19

**Mục đích**: bản port Python (float32) của nhịp cửa sổ trong `facade0` của `web/src/buildingmat.js`, để cửa thật (near) trùng cửa vẽ (xa).

## Bản đồ
`bh2` (hash GLSL, sin tính đúng làm tròn từ đối số float32), `m/ad/hid` (phép nhân/cộng float32 như GLSL), `bay_width` (bề rộng gian theo kiểu), `shop_rect` (dải cửa hàng tầng trệt nhà ống/tập thể), `windows(st, seed, fh, L, H, kind)` -> danh sách ô: `t` (win/door/shop), `fi`, `u`, `v0`, `w`, `h`, cờ `hole/shut/lit/dark/curtain/open`, `bi`, `nb`, `side`.

## Liên quan
web/src/buildingmat.js — qua: hash + công thức `bwid/nb/szF/szH/sill/rb` (đổi một phía = sửa phía kia); bldg.py — qua: seed/floorH trên lưới 1/256 + `pin_range`; neardetail.py (dùng), wl_check.py (kiểm).

## Được dùng bởi
neardetail.py, wl_check.py

## Ghi chú
Nhà hiện đại (kiểu 3) trả rỗng (tường kính vẽ). Tường hông (`kind ≥ 1`) dùng bố cục thưa của shader (`bw = 3,6 + 1,4·fract(seed·0,31)`). GPU `sin()` không chắc đúng từng bit → vài cờ từng ô có thể lệch trên vài GPU.

**2026-12-19**: không đổi code. Nhánh tường thưa (`kind >= 1`) nay là nguồn vị trí cửa 3D thật cho tường hông/sau (`neardetail.side_units`, tầng ≤ 3) — đổi nhịp phía shader = đổi cả ở đây. Cập nhật: 2026-12-19
