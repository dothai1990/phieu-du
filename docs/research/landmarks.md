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

## Nhóm B (2026-12-29): hồ + phố cổ + phía tây (lm_1229b B)

Nguồn: ảnh gallery `web/assets/places/<id>/` (Commons, đã ghi giấy phép trong places.json) + ảnh Thủy Tạ Hồ Gươm CC0 ở `data/work/fix_1229/places/web/assets/places/NhaThuyTa/01.webp`; footprint + số tầng OSM trong `data/raw/landmarks/ha-noi/footprints.json`. Lượt này KHÔNG tải thêm ảnh Commons (hết ngân sách lượt); các ý dưới đây đọc từ ảnh gallery, chỗ nào đoán ghi `verify`. Hướng: mét footprint (+x đông, +y bắc); game x = fx, z = −fy; yaw 0 nhìn về −z game, 180 về +z, 90 về −x.

- **Nhà thờ Lớn** (ảnh 01): đá xám nâu ấm, ám đen thành vệt dưới mọi gờ; tượng Đức Mẹ trắng trên bệ đá cao nhiều bậc giữa sân trước cửa chính, quanh là chậu bonsai + bồn hoa; cây lớn hai bên. Dựng: đá ấm hơn, tượng + bệ ~6,9 m ở 22 m trước mặt tiền, 4 chậu bonsai. Cây: groundgen (chưa sửa).
- **Nhà tù Hỏa Lò** (01): OSM w340128580, 2 tầng, cạnh dài phía đông ~59 m (phố Hỏa Lò). Cổng: tường vàng, 2 mảng đá hộc xám nâu cao ~6,5 m hai bên, vòm tròn đen ~3,8 m, băng đen cong mang chữ "MAISON CENTRALE" (D25 → băng trơn), trụ kem, gờ + attic. Khối cổng rộng ~15 m (`verify` bề rộng).
- **Rạp Công Nhân** (01): OSM w1582903215, 5 tầng, mặt bắc (Tràng Tiền) ~23 m. Mặt kem tân cổ điển, gian giữa: tường kính xanh ngọc + ô quạt bán nguyệt lớn trên cùng, mái hiên cong xanh đậm trên lối vào; hai bên cửa cao, trụ áp.
- **Bảo tàng Phụ nữ VN** (01): khối trắng ~5–6 tầng, gian tháp giữa có lưới ô kính màu (đỏ/vàng/lam/lục/hồng), sảnh có mái phẳng + bậc rộng, sân trước có xe. Mặt chính chọn cạnh nam 44,8 m (`verify`: ảnh có thể chụp từ sân phía Lý Thường Kiệt hay Lý Thái Tổ).
- **Chợ Hàng Da / Hàng Da Galleria** (01): OSM w28847036, cạnh đông ~51,6 m. Tấm mái đua đen rất lớn ở trên, băng trang trí đỏ + băng rôn ở trệt, lối vào giữa, bậc rộng ~6 bậc.
- **Nhà hát Hồng Hà** (01): OSM w700853373, mặt tây (Đường Thành). Vàng kem kiểu Pháp, trệt cửa cuốn, tầng trên cửa cuốn cao, gian giữa có trán cong + cột cờ.
- **Nhà hàng Thủy Tạ** (CC0): OSM w1117240270, 2 tầng, dải cong ~38 × 10 m bờ tây bắc. Hai tầng vàng kem, hiên/ban công nhìn ra hồ, sàn sát mặt nước. Mái: ngói thấp (`verify`, ảnh là ảnh đêm).
- **Bưu điện, Tháp Rùa, Ngọc Sơn, Thê Húc, Tràng Tiền Plaza**: lượt này không sửa (Bưu điện vừa dựng lại sáng nay; Ngọc Sơn mái dùng `M_RoofTile` chung trong bl_common — không được sửa; Tháp Rùa tối do texture `thaprua_tex` → để lượt sau).

## Khu phố Pháp: Hilton, Nhà hát Lớn, Metropole, UBND, Bắc Bộ Phủ, Tòa án, Hòa Phong (2026-12-29, lm_1229b A)

Ảnh game trước/sau + ảnh thật: `web/_shots/lm_1229b/A/sheet.jpg`. Góc chụp `data/work/lm_1229b/A/views.json` (tạo bằng `mkviews.py`, góc cao 12–26 m cho khỏi bị cây che). Toạ độ dưới đây là mét game (x đông, z = −y OSM, nam là +z), lấy từ `data/raw/landmarks/iconic_osm.json`.

### Khách sạn Hilton Opera (w37933051, 1999)
- Ảnh Commons: `File:Hilton_Hanoi_Opera_hotel.JPG` (PD), `File:Khách_sạn_Hilton_Hanoi_Opera,_Hà_Nội_002.JPG` (CC BY-SA 4.0), `File:Bride&Bridegroom_at_HiltonHanoiOpera.PNG` (CC BY-SA 3.0), `File:Nhà_hát_Lớn_Hà_Nội_-_2022-09-02_03.jpg` (CC BY-SA 4.0, thấy Hilton cạnh Nhà hát từ quảng trường).
- Chân nhà OSM: dải cong 27 điểm, khung x 505–614, z 578–646, sâu khoảng 20–25 m; mũi tây bắc (505–519, 578–587) nhìn ra quảng trường Cách mạng Tháng Tám, đầu đông (609–614, 612–635).
- Dáng thật: sơn vàng bơ nhạt, gờ trắng, khoảng 7 tầng (trệt cao cửa vòm + 6 tầng), tầng mái xám. Lầu cửa ở mũi tây bắc cao hơn hai cánh: một vòm lớn khung trắng chạy qua nhiều tầng, hai cặp cột trắng khổng lồ, trán tam giác, chân đá granite đen (đài phun nước). Số tầng chính xác: `verify`.

### Nhà hát Lớn
- Mặt tây (quảng trường) trong game đúng kiểu sau đợt sửa mái đá: 3 vòm đá xám, khối vàng gờ trắng. Trong khuôn viên phía nam vẫn còn nhà tile tự sinh (nhà mái đỏ, cột nâu cao): lỗi kiểm kê (`inventory.py`, không thuộc phần mô hình).

### Metropole
- Ảnh `web/assets/places/Metropole/01.webp`: tường trắng, chớp xanh lá, ban công, mái hiên phẳng trắng trên cột tròn có chữ "Hotel Metropole" (không vẽ chữ, D25). Game sau sửa sáng nay đã có đủ chớp, ban công, mái hiên, mái đá có cửa mái.

### UBND Hà Nội (79 Đinh Tiên Hoàng)
- Chân nhà OSM là chữ U mở về phía hồ (tây): mặt giữa lùi vào ở x ≈ 166–176, z 31–81 (5 đoạn so le), hai cánh nhô ra tới x 151 (bắc) và 136 (nam). `front_edge` chọn nhầm đầu cánh bắc nên khối giữa nằm ở góc. Ảnh `UBNDHaNoi/01`: khối giữa ốp đá trắng xám, cao hơn hai cánh, hai dải đỏ nâu đứng ở hai mép, quốc huy gần đỉnh, cột cờ và hàng rào cây phía trước.

### Bắc Bộ Phủ (12 Ngô Quyền)
- Nhà quay mặt đông ra phố Ngô Quyền; phía tây là vườn trong khuôn viên tới phố Lý Thái Tổ (game: sân lát trống x 215–274). Ảnh `BacBoPhu/01`: hàng rào sắt chân trắng, trụ cổng, bồn cỏ, cây lớn, cờ.

### Tòa án Nhân dân Tối cao + Tòa thượng thẩm
- Ảnh gallery `ToaAnToiCao/01` là toà mới (vòm tròn, hàng cột, kem trắng) nhìn từ phố Hai Bà Trưng (bắc); qua hàng cột thấy toà vàng cũ phía sau. Game: toà mới `iconic.toa_an` đúng kiểu.
- Toà cũ (Palais de Justice 1906, OSM w704134579, x −605…−522, z 399–447) ở phía nam, mặt chính ra phố Lý Thường Kiệt: vàng, trệt trên nền cao + 1 tầng, trụ trắng, mái mansard xám, khối giữa nhô có hàng cột lớn, bậc thềm rộng, trán tam giác. Trước đây là khối tự động.

### Tháp Hòa Phong
- Có trong game (x 82–87, z 270–276, gạch cũ + 2 tầng vữa cam hồng). Từ trên cao nhìn thấy đỉnh tháp giữa tán cây; từ phố và từ hồ bị cây ven hồ (lớp cây/đất, không thuộc mô hình) che gần hết.
