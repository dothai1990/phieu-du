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

## Công trình biểu tượng (2026-12-24)
Nguồn chân nhà: OSM (ODbL) ảnh chụp `base_20261217`. Ảnh tham chiếu Wikimedia Commons (chỉ để dựng, không đưa vào game):
- Nhà Hát Lớn — "Hanoi Opera House, 24 December 2016.jpg", xiquinhosilva, CC BY 2.0
- Nhà thờ Lớn — "St. Joseph's Cathedral - 50129345872.jpg", John Ragai, CC BY 2.0
- Bưu điện Hà Nội — "04482-Hanoi (32954147035).jpg", xiquinhosilva, CC BY 2.0
- Tràng Tiền Plaza — "Tràng Tiền Plaza - 2022-09-02 01.jpg", The Hanoian, CC BY-SA 4.0
- UBND TP Hà Nội — "04418-Hanoi (32139738503).jpg", xiquinhosilva, CC BY 2.0
- Ngân hàng Nhà nước — "State Bank of Vietnam.JPG", Daaé, public domain
- Bắc Bộ Phủ — "Bắc Bộ phủ - 2022-09-02 01.jpg", The Hanoian, CC BY-SA 4.0
- Metropole — "Hotel Metropole Hanoi 0419.JPG", Gryffindor, CC BY-SA 3.0
Số đo dùng (verify nếu không ghi nguồn): Nhà thờ Lớn dài 64,5 m, rộng 20,5 m, tháp 31,5 m; Nhà Hát Lớn thân ~16 m + vòm, tháp sân khấu ~31 m (verify); Bưu điện 4 tầng lá đứng trắng + tháp đồng hồ giữa mái (ảnh); Tràng Tiền Plaza 19 m (OSM height) + vòm góc; Ngân hàng NN 3 tầng (OSM) + tháp tròn góc bậc thang (ảnh); Bắc Bộ Phủ 2 tầng + mái mansard nâu (OSM roof:colour #8C6D63); Metropole 4 tầng trắng cửa chớp đen; Tháp Hòa Phong 3 tầng ~13 m (verify); Tòa án Tối cao 2 tầng cao + mansard (verify); Bưu điện Lê Thạch 3 tầng kem + mansard (ảnh so thật `dth`). Hàm Cá Mập: đã phá dỡ, OSM 2026-12-17 không còn.

## Công trình biểu tượng (2026-12-24)
Nguồn chân nhà: OSM ảnh chụp `base_20261217` (ODbL). Hàm Cá Mập: OSM 2026-12-17 không còn nhà ở quảng trường Đông Kinh Nghĩa Thục (đã phá). Ảnh tham chiếu (Wikimedia Commons, `data/raw/landmarks/refs/iconic/refs.json`):
- Nhà Hát Lớn: "Hanoi Opera House, 24 December 2016" — xiquinhosilva, CC BY 2.0.
- Nhà thờ Lớn: "St. Joseph's Cathedral - 50129345872" — John Ragai, CC BY 2.0.
- Bưu điện Hà Nội: "04482-Hanoi (32954147035)" — xiquinhosilva, CC BY 2.0.
- Tràng Tiền Plaza: "Tràng Tiền Plaza - 2022-09-02 01" — The Hanoian, CC BY-SA 4.0.
- UBND TP: "04418-Hanoi (32139738503)" — xiquinhosilva, CC BY 2.0.
- Ngân hàng Nhà nước: "State Bank of Vietnam.JPG" — Daaé, public domain.
- Bắc Bộ Phủ: "Bắc Bộ phủ - 2022-09-02 01" — The Hanoian, CC BY-SA 4.0.
- Metropole: "Hotel Metropole Hanoi 0419.JPG" — Gryffindor, CC BY-SA 3.0.
Chỉ dùng để nhìn khối/màu (không đưa ảnh vào game). Số đo `verify`: Nhà thờ 64,5 × 20,5 m, tháp 31,5 m; Nhà Hát Lớn cao ~34 m tới mái sân khấu; hướng mặt chính Nhà Hát (WNW), Tòa án Tối cao (Bắc), Bưu điện Lê Thạch (Bắc); UBND/Tòa án/Hòa Phong/Bà Kiệu dựng theo trí nhớ kiểu dáng (chưa có ảnh). Màu tường lấy `building:colour` OSM khi có (Nhà Hát #FAEBBC, Bắc Bộ Phủ #DFC86D).
## Vòng sửa 2: ảnh 4 nhà + tầng tự động (2026-12-24)
Ảnh (Commons, đã xem bằng mắt; chi tiết trong `data/raw/landmarks/refs/iconic/refs.json`):
- Tháp Hòa Phong: `ThapHoaPhong.jpg` (The Hanoian, CC BY-SA 4.0), `_2.jpg` (Newone, CC BY-SA 4.0). Chân vuông ~4,9×4,4 m, cao ~9–10 m; bệ gạch cũ ~4,3 m (#8A5A48) có cửa vòm xuyên đông–tây ~1,5×3 m, bia chữ 報恩; lan can + trụ góc có thú đá; 2 tầng vữa hồng đất (#C98F72) ~2 m, gờ cong; búp sen.
- Đền Bà Kiệu: `DenBaKieu.jpg` (Richard Mortel, CC BY 2.0). Nhà cổng 1 tầng ~8×5,5 m, cao ~5 m; trụ/tường vữa xám (#9A9C98), 3 ô sơn đỏ (#9B1B1B) chỉ vàng, song vàng trên cửa giữa; mái ngói cũ rêu (#6B5B3A) thấp, diềm vàng; 2 trụ cổng cao 5–6 m. Hướng mặt: ra hồ (tây) — `verify`.
- Tòa án Tối cao: chân OSM w1088847126 là NHÀ MỚI. `ToaAnToiCao.jpg` (Newone, CC BY-SA 4.0): đá vôi kem (#E4DCCB), 5 tầng + mansard xanh xám (#4A5568) hai đầu, lầu tròn có hàng cột mở + vòm thấp, cột khổng lồ 2 tầng, lan can mái. Nhà cũ vàng (#D9A42B) phía sau = `ToaThuongTham` (`ToaAnToiCao_2.jpg`, Hoangkid, CC BY-SA 3.0). Ảnh chụp từ phố, nhà cũ phía sau (phía nam) → mặt chính quay bắc (Hai Bà Trưng) — `verify`.
- Bưu điện Lê Thạch: `BuuDienLeThach.jpg` (bưu ảnh Dieulefils "Hôtel des Postes", PD), `_2.jpg` (Nguyenmy2302, CC BY-SA 4.0). Vữa kem (#E9E1CC), 3 tầng + mansard đá đen (#5C6068) có cửa mái trán; tầng trệt vòm cuốn có đá khoá; chớp xanh sẫm (#2F4A3A); trụ áp, gờ. Cạnh dài hướng 110°/290°; mặt dài nhìn ra phố Lê Thạch: nhà nằm phía NAM bưu điện chính (vĩ độ thấp hơn) và số 2A Đinh Lễ → giữ mặt BẮC — `verify` (agent ảnh đoán nam).

Tầng tự động (procedural.py): họ kiến trúc lấy từ start_date / Wikidata P571 (`wikidata_era.json`: Nhà Hát Lớn 1911, Hỏa Lò 1896, Nhà thờ Lớn 1886, Hilton 1999, Bảo tàng Phụ nữ 1987, Tràng Tiền 1901), thẻ tầng/cao, chức năng. Gợi ý tay `HINTS` (Vietcombank 2001 tháp khung granite kính xanh; BIDV 2010 kính băng; Tung Shing 2000 đá + cửa đôi; Hilton/Hotel de l'Opera tân cổ điển; Nhà hát Hồ Gươm 2017 có vòm; thư viện = Đông Dương…) là từ trí nhớ → `verify`. Màu theo ảnh phố Hà Nội: vàng Đông Dương, kem, be, chớp xanh lá, ngói đỏ, mansard đá đen.

## Vòng 3: 4 mục là điểm OSM (2026-12-25)
Ảnh (Commons, đã xem bằng mắt, chỉ để nhìn khối/màu; `data/raw/landmarks/refs/iconic/refs.json`):
- Tượng đài Lý Thái Tổ: `LyThaiToStatue.jpg` "Statue of Ly Thai To near Ho Hoan Kiem in 2014" — Vuong Tri Binh, CC BY-SA 4.0; `_2.jpg` "Tượng Lý Thái Tổ" — William Whyte, CC BY-SA 2.0; `_3.jpg` "Ly Thai To statue" — thalling55, CC BY 2.0. Tượng đồng tay phải giơ, tay trái ôm cuộn chiếu, mũ bình thiên; khối bệ đồng sẫm trên đế bậc; sân lát + lan can đá trắng thấp. OSM: điểm n443033827 (height 10.1), bệ = way w704153598 (5,5 m vuông, height 3,3; thành phố đang vẽ hộp → đưa vào kiểm kê). Tỉ lệ ảnh: tượng ~64 % tổng cao. Hướng quay về hồ (tây) `verify`.
- Đài tưởng niệm Lê Thái Tổ: KHÔNG tìm thấy ảnh tự do (tìm 7 cụm từ; tự động chỉ ra trang PDF → bỏ). Mô hình theo mô tả: tượng đồng chống kiếm ~3,4 m, bệ đá sáng ~2,9 m, sân cao 0,9 m có bậc — mọi số đo `verify`. OSM: điểm n4742507123 ở vườn bờ tây, có way bậc (steps) quanh điểm; Đình Nam Hương (w701882971) cách 4 m phía tây → sân dời 2 m về đông.
- Nhà 48 Hàng Ngang: KHÔNG có ảnh tự do (Commons chỉ có ảnh chân dung ông Trịnh Văn Bô). Điểm n445345255 nằm trong lô ống w1510707032 (~42 × 3,3 m, mặt phố Hàng Ngang hướng ĐĐB) → lô vào kiểm kê. Nhà ống 2 tầng, cửa ván, ban công sắt, cửa chớp xanh, mái ngói — `verify`.
- Chùa Lý Triều Quốc Sư: `ChuaLyTrieu.jpg` "Chùa Lý Triều Quốc Sư" — Nguyễn Thanh Quang, CC BY-SA 3.0; `_2.jpg`, `_3.jpg` "Lý Quốc Sư Pagoda 1/2" — Christophe95, CC BY-SA 4.0. Tam quan vàng sát phố (cửa vòm giữa, tầng trên + biển, mái ngói cong, 2 trụ biểu đầu búp sen), tường vàng mũ ngói; sân hẹp; chính điện vàng, cửa/cột son, mái ngói sẫm cong. Điểm n445345257 không nằm trong way nhà nào (way gần nhất 9 m) → không bỏ nhà; tim phố Lý Quốc Sư cách 11,8 m hướng ĐĐB (OSM highways) → cổng quay ra đó. Kích thước chính điện 9 × 8 m `verify`.
