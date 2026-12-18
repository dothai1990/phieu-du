# Công trình biểu tượng quanh Hồ Gươm — nghiên cứu cho mô hình 3D

Cập nhật: 2026-12-18 (Tháp Rùa: `docs/research/thaprua.md`; cầu Thê Húc + Đắc Nguyệt Lâu: `docs/research/thehuc.md`). Dùng cho `pipeline/landmarks/build_landmarks.py`. Số chưa kiểm chứng ghi `verify`.
Vị trí lấy từ OSM (`data/raw/landmarks/osm.json`, © OpenStreetMap contributors, ODbL) qua `pipeline/geo.py`. Tọa độ (Đông, Bắc) mét so với tâm hồ.

## Vị trí và hướng (OSM, đã kiểm)
| Công trình | OSM | Vị trí (E, N) m | Ghi chú |
|---|---|---|---|
| Tháp Rùa | way 178995269 (hình chữ nhật 4,5 × 6,3 m) | (-21,5; -102,6) | Trục dài theo Bắc–Nam, khớp số đo 6,28 × 4,54 m |
| Đảo/gò Rùa | way 9566428 (`place=islet`) | tâm (-22; -103), ~22 × 26 m | Dùng đúng đường viền OSM |
| Cầu Thê Húc | way 9566542 (2 nút) | bờ (52,4; 215,8) → đảo (6,3; 220,3), dài 46,3 m | Nguồn nói ~45 m, khớp |
| Đảo Ngọc | way 39168425 | tâm (-9; 209), ~44 × 55 m | Đường viền OSM |
| Đền Ngọc Sơn | way 178995262 (`height=12`) | tâm (-13; 213) | OSM chỉ có mặt bằng cả cụm ~26 × 27 m |
| Đình Trấn Ba | way 178995271 | (-7,7; 187,0) | Mặt bằng OSM 8,5 × 9,5 m (gồm mái) |
| Tháp Bút | way 1580455261 (gò tròn r≈5 m) + node 5857310193 (`height=12`) | (92,3; 202,4) | |
| Đài Nghiên | **không có trong OSM** | đặt tại đầu cầu phía bờ, ~ (55; 215,6) | `verify` vị trí chính xác |

## Tháp Rùa (Turtle Tower)
Đã dựng lại theo ảnh thật 2026-12-18; mô tả chi tiết, số đo từng tầng, chỗ mô hình cũ sai: **`docs/research/thaprua.md`**. Tóm tắt: 4 tầng (tầng 1–2 có hốc chìm + cửa vòm nhọn xuyên thủng, 3/2 cửa, sân thượng phẳng có tường chắn/lan can — không có mái cong), tầng 3 có cửa tròn mặt Đông, mái ngói thấp, vọng lâu tầng 4, mái trên cùng có 2 rồng + viên ngọc (không có sao đỏ), cao ~8,8 m, vữa xám trắng loang đen/rêu; gò cỏ + sậy, không viền đá lộ, không cây to. Nguồn: vi.wikipedia "Tháp Rùa" (https://vi.wikipedia.org/wiki/Tháp_Rùa), OSM way 178995269 / 9566428, ảnh Wikimedia Commons (`data/raw/landmarks/refs/thaprua/refs.json`).

## Cầu Thê Húc
Đã dựng lại theo ảnh thật 2026-12-18: mô tả chi tiết, số đo, chỗ mô hình cũ sai, Đắc Nguyệt Lâu và cổng đầu cầu phía bờ: **`docs/research/thehuc.md`** (nguồn ảnh `data/raw/landmarks/refs/thehuc/refs.json`). Phần dưới là ghi chép cũ.
- Xây 1865 (Nguyễn Văn Siêu, Tự Đức), cháy 1887, dựng lại 1897, sập 1952, dựng lại 1953 (kts Nguyễn Bá Lăng), móng bê tông cốt thép (https://en.wikipedia.org/wiki/Th%C3%AA_H%C3%BAc_Bridge).
- 15 nhịp, 32 cột gỗ tròn xếp 16 đôi; cầu cong như cầu vồng, lan can gỗ sơn đỏ sẫm, chữ "Thê Húc" thếp vàng (vi.wikipedia, trích Thanh Niên 2012: https://vi.wikipedia.org/wiki/Cầu_Thê_Húc). Dài ~45 m (vinwonders, https://vinwonders.com/vi/wonderpedia/news/cau-the-huc/), OSM đo 46,3 m.
- `verify`: bề rộng mặt cầu (đặt 2,9 m), độ vồng (đặt cao thêm 1,7 m so với hai đầu), chiều cao lan can (1,0 m), cột trụ cắm sâu tới -1,8 m.

## Đền Ngọc Sơn, Đắc Nguyệt Lâu, Trấn Ba Đình
- Đền xây đầu thế kỷ 19, thờ Văn Xương, Trần Hưng Đạo… (https://en.wikipedia.org/wiki/Ng%E1%BB%8Dc_S%C6%A1n_Temple). Cụm gồm Tháp Bút, Đài Nghiên, Đắc Nguyệt Lâu, Đình Trấn Ba (cùng nguồn).
- Đền chính: hai ngôi nối liền nhau, ngôi phía Bắc thờ Trần Hưng Đạo và Văn Xương; bệ đá cao ~1 m trong hậu cung (https://vi.wikipedia.org/wiki/Đền_Ngọc_Sơn). Mô hình hóa: 2 tòa quay mặt Đông, nền đá, tường vàng nâu, cột đỏ, mái ngói cong, nóc có "lưỡng long chầu nguyệt" (đĩa tròn) — bố cục/kích thước `verify`.
- Đắc Nguyệt Lâu: cổng đền ở đầu cầu, hai tầng, 2 cửa sổ tròn, hai mái ở tầng trên (anninhthudo.vn, https://anninhthudo.vn/thap-but-dai-nghien-post39565.antd); dưới bóng đa cổ thụ (vi.wikipedia). Kích thước (5,2 × 3,6 m, cao ~8 m) `verify`.
- Trấn Ba Đình: mặt bằng vuông, mái hai tầng (8 mái), 8 cột: 4 cột ngoài đá, 4 cột trong gỗ (vi.wikipedia). Kích thước `verify`.

## Tháp Bút và Đài Nghiên
- Tháp Bút: tháp đá trên núi Ngọc Bội, đỉnh như ngọn bút lông dựng ngược, thân khắc "Tả Thanh Thiên" (vi.wikipedia). OSM ghi `height=12` (có thể gồm gò); nhiều bài ghi 5 tầng, ~9 m (**không xác nhận được** trong lần tra) → dùng thân tháp 9 m trên gò 1,3 m `verify`.
- Đài Nghiên: cửa vòm cuốn, trên đặt nghiên đá hình nửa quả đào, ba con ếch đội (vi.wikipedia). Nghiên dài 0,97 m, rộng 0,8 m, cao 0,3 m (anninhthudo.vn / mia.vn: https://mia.vn/cam-nang-du-lich/kham-pha-thap-but-dai-nghien-17337) — em phóng ~15% cho dễ thấy. Kích thước cổng (3,8 × 3,5 m) `verify`.

## Texture (CC0)
Poly Haven không tải được từ mạng này (`dl.polyhaven.org` trả 503), nên dùng **ambientCG** (CC0, https://ambientcg.com), bản 1K-JPG, cache ở `data/raw/textures/landmarks/`, nhuộm màu + thu nhỏ (diffuse 1024/512, normal 512/256) trong `bl_common.py`:
| Dùng cho | ambientCG |
|---|---|
| Mái ngói | RoofingTiles006 |
| Tường vữa (rêu/vàng/trắng) | Plaster003 (3 màu nhuộm) |
| Gỗ sơn đỏ, ván cầu, cột cầu | Planks012 (nhuộm đỏ / nâu) |
| Đá tháp | Concrete034 (nhuộm xám/trắng) |
| Đá viền đảo | Rock030 |
| Cỏ | Grass004 |
| Sân lát | PavingStones092 |
| Vỏ cây | Bark001 |
Tiles101 tải về nhưng chưa dùng. Tháp Rùa dùng thêm texture vẽ thủ tục (`thaprua_tex.py`) + RoofingTiles006 nhuộm xám.

## Cây trên đảo
Cây dựng bằng cụm khối low-poly (đa/liễu/cây tròn); vị trí `verify`. Cây thật của thành phố do `trees.json` của pipeline thành phố lo.
