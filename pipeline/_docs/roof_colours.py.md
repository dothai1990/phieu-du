# roof_colours.py

Cập nhật: 2026-12-31

**Mục đích**: từ ảnh trên không, suy ra LOẠI + MÀU mái cho từng nhà OSM → sidecar JSON mà `roofobs.py` đọc (`ROOFCOL`). Công cụ offline, CPU ≤ 3 luồng.

## Lệnh
```
python pipeline/roof_colours.py ha-noi --source oam                 # CC BY 4.0, chỉ ~270 m quanh 51 Trần Hưng Đạo (3 nhà)
python pipeline/roof_colours.py ha-noi --source esri --qc <thư mục>  # CHỈ CỤC BỘ: giấy phép Esri cấm ship (docs/research/roof_colour_sources.md)
```
Ra: `data/work/t1231_roofcol/roof_<nguồn>_<vùng>.json` (`--out` đổi chỗ). Ảnh vào: `experiments/realdata/cache/esri_z19_mosaic.png`; cảnh OAM tự tải vào `data/work/t1231_roofcol/cache/oam/` (18 MB). ~3 phút.

## Bản đồ
- `load_esri`/`load_oam`: lấy lại mẫu ảnh lên lưới mét cục bộ (hàng 0 = bắc).
- `register`: tìm độ lệch ảnh ↔ footprint OSM bằng tương quan cạnh (gradient) theo ô ~400 m + độ nghiêng theo chiều cao. Esri: lệch (+0,22; −0,80) m, nghiêng (−0,029; −0,084) m mỗi mét cao.
- `normalise`: chỉ chỉnh độ sáng (điểm đen, trắng, gamma theo đường nhựa); trả `neutral_ab` = a*, b* của đường (màu "xám" của ảnh; Esri ấm: 5,6 / 6,1).
- `classify_pixels`: Lab so với điểm trung tính → `t` tile_red, `r` ton_red, `g` ton_green, `b` ton_blue, `c` concrete, `w` white, `d` dark; bỏ bóng sâu + tán cây.
- `owner_raster`: nhà cao đè nhà thấp (che do ảnh xiên), co biên 0,6 m.
- `extract`: ô 2 m trong footprint → loại + độ tin 0–9 (độ thuần × tỉ lệ điểm dùng được × hệ số nhà cao: 1 đến 18 m, 0,3 từ 45 m).
- `game_colours`: màu gốc của loại (theo bảng `styles/hanoi.py`) + lệch quan sát đã giảm (0,6 L, 0,45 a/b), kẹp dải L của loại.
- `qc_sheet`: ô ảnh | màu đo | loại | màu game | màu bảng hiện tại (40 nhà ngẫu nhiên, seed 7).

## Hợp đồng sidecar
`{"_meta": {source, licence, credit, date, ship: bool, registration, normalise, counts…}, "<osm_id>": {"cls", "conf", "g": [x0, y0, nx, ny], "k": chữ loại mỗi ô ('.' = không có), "q": chữ số tin, "rgb": {chữ: [r,g,b]}}}`; ô `_meta.cell_m` m (2 m), x đông / y bắc (m, gốc `geo.py`), hàng theo y tăng dần. Không chứa điểm ảnh ảnh.

## Độ đúng (Esri, chấm mắt 2026-12-31, conf ≥ 0,5)
10 nhà mỗi loại: tile_red 10/10, ton_red 9/10, concrete 8/10, white 9/10, ton_green 6/10, ton_blue 5/10 (8/10 nếu tính cả mòng két), dark 4/10 (roofobs bỏ loại này). Đối chứng ảnh bay OAM 2,5 cm, 26 nhà: đúng nhóm màu 22/26; đỏ 15/15 dự đoán đúng, bắt được 15/18.
Màu không phân biệt được ngói với tôn sơn đỏ.

## Liên quan
heights_sidecar.py (nạp nhà), styles/hanoi.py (bảng màu gốc), docs/research/roof_colour_sources.md, data/work/t1231_roofcol/README.md (tờ QC).

## Được dùng bởi
roofobs.py (đọc file ra).
- 2026-12-31 main: --source không ship được (esri) chỉ cho --out dưới data/work/ (Opus vòng 2: đường data/raw bị git theo dõi). Bak: data/work/t1231_review/bak/roof_colours.py.before_outguard.
