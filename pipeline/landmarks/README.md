# pipeline/landmarks — công trình biểu tượng Hồ Gươm

Cập nhật: 2026-12-25 (công trình biểu tượng: 12 nhà tay `iconic.py` + tầng tự động `procedural.py` + kiểm kê chung `inventory.py`). Dựng `web/assets/landmarks.glb` (node gốc `ThapRua`, `CauTheHuc`, `DenNgocSon`, `ThapBut`, đã đặt ở tọa độ thế giới). Nghiên cứu/số đo: `docs/research/landmarks.md`. Cách chạy lại: mục "Landmarks & pigeon" trong `docs/BUILD.md`.

## Chạy
```
python pipeline/landmarks/fetch_osm.py          # data/raw/landmarks/osm.json (có .done, chạy lại là bỏ qua)
python pipeline/landmarks/fetch_textures.py     # data/raw/textures/landmarks/*.jpg (ambientCG)
sh pipeline/landmarks/blend.sh pipeline/landmarks/build_landmarks.py   # -> web/assets/landmarks.glb (~6,4 MB, Draco)
sh pipeline/landmarks/blend.sh pipeline/landmarks/preview.py landmarks # ảnh kiểm data/preview/landmarks_*.png
python pipeline/landmarks/verify_glb.py web/assets/landmarks.glb web/assets/pigeon.glb
```
`blend.sh` = `blender -b -t 4 --python <script>` (4 luồng từ 2026-12-18: nhiều job Blender chạy cùng lúc); script tự hạ ưu tiên xuống BELOW_NORMAL.

## File
| File | Việc |
|---|---|
| `fetch_osm.py` | Tải OSM khu Ngọc Sơn/Tháp Rùa (Overpass + mirror, retry) |
| `fetch_textures.py` | Tải texture CC0 ambientCG |
| `bl_common.py` | Thư viện Blender dùng chung (cả bồ câu): vật liệu, Builder mesh, mái cong, vòm nhọn, xuất glb |
| `build_landmarks.py` | Dựng 4 công trình + đảo + cây, xuất glb (Tháp Rùa gọi `thaprua.py`) |
| `thaprua.py` | Tháp Rùa + gò dựng theo ảnh thật (hốc/cửa vòm, gờ, lan can, mái, rồng, sậy) |
| `thaprua_tex.py` | Texture vữa cũ vẽ thủ tục cho Tháp Rùa (cache `data/raw/textures/landmarks/thaprua/`) |
| `thehuc.py` | Cầu Thê Húc (ván dọc, 16 cặp cột nghiêng + chân bê tông, lan can chữ X mũ đèn lồng), Đắc Nguyệt Lâu (xám, ô xanh phượng, 2 mái), cổng đầu cầu phía bờ — theo ảnh thật |
| `thehuc_tex.py` | Texture thủ tục cho cầu/cổng (cache `data/raw/textures/landmarks/thehuc/`) |
| `thehuc_preview.py`, `thehuc_cmp.py` | Render kiểm riêng cầu + cổng, ghép ảnh thật | ảnh dựng (`data/preview/thehuc_cmp_*.png`) |
| `iconic_inventory.py` | Danh sách tay Hà Nội (39 nhà, ưu tiên 1–3) → `data/raw/landmarks/inventory.json` + chân nhà `iconic_osm.json` |
| `inventory.py` | Kiểm kê chung mọi vùng (OSM + Wikidata, chấm điểm) → `data/raw/landmarks/<vùng>/inventory.json`, `footprints.json` |
| `fetch_iconic_refs.py` | Ảnh tham chiếu Commons giấy phép tự do → `data/raw/landmarks/refs/iconic/` |
| `iconic_points.py` | 4 mô hình tay cho mục là điểm OSM (tượng Lý Thái Tổ, Lê Thái Tổ, Nhà 48 Hàng Ngang, Chùa Lý Triều) |
| `iconic_nhahatlon.py` | Nhà hát Lớn dựng lại theo ảnh Commons (2026-12-29): lầu góc vòm đá, hàng cột 5 nhịp, bậc thềm, vòm khán phòng; `iconic.BUILDERS['NhaHatLon']` gọi muộn |
| `iconic_metropole.py` | Metropole dựng lại theo các khối `building:part` OSM (cánh cổ Ngô Quyền/Lê Phụng Hiểu, Opera Wing 7 tầng, khối sân), trắng chớp xanh mái đá (2026-12-29) |
| `iconic_hilton.py` | Khách sạn Hilton Opera (2026-12-29): dải cong vàng nhạt 7 tầng, lầu cửa trán tam giác + vòm lớn + cột đôi ở mũi nhìn ra quảng trường; `iconic.BUILDERS['HiltonOpera']` gọi muộn |
| `iconic_toathuongtham.py` | Tòa Thượng thẩm (Palais de Justice 1906, 2026-12-29): vàng, mansard đá, khối giữa hàng cột + bậc thềm mặt Lý Thường Kiệt; `iconic.BUILDERS['ToaThuongTham']` |
| `iconic.py` | 12 công trình tay theo ảnh (Nhà Hát Lớn, Nhà thờ Lớn, Bưu điện, Tràng Tiền Plaza, UBND, Ngân hàng NN, Bắc Bộ Phủ, Metropole, Tháp Hòa Phong, Đền Bà Kiệu, Tòa án Tối cao, Bưu điện Lê Thạch) + bộ kit mặt tiền Pháp |
| `iconic_nhatholon.py` | Nhà thờ Lớn dựng lại theo ảnh (2026-12-29): 3 phần mặt tiền bằng nhau, 2 tháp 31,5 m đỉnh bằng + lan can hở + chóp góc, trán nhọn + đồng hồ + hoa hồng nhỏ, đá xám có vệt mưa/mảng sáng, thân bên vữa sáng, mái đỏ nâu; hàm `faces` dùng chung |
| `iconic_buudien.py` | Bưu điện Hà Nội (khối 1970s, Đinh Tiên Hoàng) dựng lại theo ảnh (2026-12-29): trắng ngà, lá đứng + gờ bậu, màn lưới ô vuông giữa, trệt kính sau trụ đá nâu, nhà tum + tấm biển trơn (D25) + tháp đồng hồ vuông |
| `iconic_phocu.py` | 6 địa điểm gallery trước chỉ có khối tự động, dựng tay theo ảnh (2026-12-29): Hỏa Lò (cổng vòm + đá hộc), Rạp Công Nhân (kính xanh ngọc + ô quạt + mái hiên cong xanh), Bảo tàng Phụ nữ (ô kính màu), Chợ Hàng Da (mái đua đen + bậc), Nhà hát Hồng Hà (trán cong), Thủy Tạ (hiên trên mặt hồ) |
| `procedural.py` | Tầng tự động: khối từ thẻ Simple 3D Buildings hoặc kit mặt tiền theo phong cách vùng |
| `build_iconic.py` | Dựng riêng công trình (tay, `--proc` thêm tự động) → `data/work/landmarks/iconic.glb` + ảnh kiểm |
| `iconic_cmp.py` | Ghép ảnh thật / ảnh dựng → `data/preview/landmark_<Node>_cmp.jpg`, `landmark_sheet.jpg` |
| `iconic_inventory.py` | Danh sách tay công trình biểu tượng Hà Nội (39 mục, ưu tiên 1–3) → `data/raw/landmarks/inventory.json` + `iconic_osm.json` |
| `inventory.py` | Kiểm kê MỌI vùng (`--region <id> [--wikidata]`) → `data/raw/landmarks/<id>/inventory.json` + `footprints.json` |
| `fetch_iconic_refs.py` | Ảnh tham chiếu Commons giấy phép tự do → `data/raw/landmarks/refs/iconic/` |
| `iconic.py` | Kit mặt tiền + 12 công trình tay (Nhà Hát Lớn, Nhà thờ Lớn, Bưu điện, Tràng Tiền Plaza, UBND, Ngân hàng NN, Bắc Bộ Phủ, Metropole, Tháp Hòa Phong, Đền Bà Kiệu, Tòa án Tối cao, Bưu điện Lê Thạch) |
| `procedural.py` | Tầng tự động: họ kiến trúc theo dữ liệu (thuộc địa Pháp, Đông Dương, XHCN, hiện đại, tháp kính, đền chùa, nhà thờ), ngân sách 8k tam giác/nhà |
| `geom2d.py` | Hình học 2D thuần Python: thu vào an toàn (sửa lỗi mái lật), hộp định hướng |
| `fetch_wikidata.py` | Năm xây P571 + phong cách P149 từ Wikidata → `data/raw/landmarks/<vùng>/wikidata_era.json` |
| `build_iconic.py` | Dựng riêng iconic (+`--proc`) → `data/work/landmarks/*.glb` + ảnh `data/preview/landmark_<Node>.png` |
| `iconic_cmp.py` | Ghép ảnh thật / ảnh dựng → `data/preview/landmark_<Node>_cmp.jpg`, `landmark_sheet.jpg` |
| `preview.py` | Nhập lại glb vào Blender sạch, render ảnh kiểm (landmarks hoặc pigeon) |
| `solid_cells.mjs` | ô đặc thấp của mô hình công trình -> `road_clear.py` |
| `verify_glb.py` | Đọc glb bằng Python thuần: tên node, animation, bbox, tri, dung lượng |
| `blend.sh` | Lệnh chạy Blender không giao diện |
| `_docs/<file>.md` | Mô tả từng file |

## Liên kết
- `pipeline/geo.py`: phép chiếu duy nhất (`to_blender`); glTF +Y-up đổi ra +X Đông, −Z Bắc.
- `pipeline/pigeon/build_pigeon.py` dùng `bl_common.py` (lower_priority, reset_scene).
- Cầu Thê Húc: ảnh tham chiếu `data/raw/landmarks/refs/thehuc/` (+`refs.json`), mô tả `docs/research/thehuc.md`, ảnh so sánh `data/preview/thehuc_cmp_*.png`.
- Tháp Rùa: ảnh tham chiếu `data/raw/landmarks/refs/thaprua/` (+`refs.json`), mô tả `docs/research/thaprua.md`, ảnh so sánh `data/preview/thaprua_cmp_*.png`.
- Ra: `web/assets/landmarks.glb` → `web/src/main.js` thêm vào cảnh; `manifest.json` do `write_manifest.main()` ghi, gọi ở cuối build_landmarks/build_pigeon/build_city. Mesh `CauTheHuc_DeckCollider` là sàn va chạm vô hình (web xử lý theo tên "Collider"). Cây dùng thẻ lá `M_LeafCard` (cần `data/work/tex/leaf.png`).
- Nền hồ/đất do `city.glb` lo; đảo ở đây có viền đá xuống tới -1,5 m (mặt hồ -0,6 m) để không hở.

## Công trình biểu tượng (2026-12-24)
- Chạy: `python pipeline/landmarks/iconic_inventory.py` → `python pipeline/landmarks/inventory.py --region ha-noi --wikidata` → `python pipeline/landmarks/fetch_iconic_refs.py` → `blender -b -t 3 --python pipeline/landmarks/build_iconic.py -- [--proc] [Node ...]` (giữ khóa `data/work/.blender.lock`) → `python pipeline/landmarks/iconic_cmp.py`. Bản game: `build_landmarks.py` tự gọi cả hai tầng (ghi vào `web/assets` chỉ khi main cho phép; thử thì `LANDMARKS_OUT=data/work/landmarks/landmarks.glb`).
- 3 tầng: (1) tay theo ảnh = `iconic.py` (ưu tiên 1 có trong danh sách tay); (2) tự động = `procedural.py` cho mọi nhà còn lại trong `inventory.json`; (3) nhà thường = pipeline thành phố. Nhà trùng landmark phải bị `zone.py` bỏ (hook gửi main: `landmarks.dropIds`).
- Ảnh tham chiếu + giấy phép: `data/raw/landmarks/refs/iconic/refs.json`; ghi công ở `docs/research/landmarks.md` mục "Công trình biểu tượng (2026-12-24)".

## Dựng kỹ công trình cho vùng mới (việc giao agent)
Mẫu giao việc (chép vào brief, thay `<vùng>`):
> Dựng tay công trình ưu tiên 1 của vùng `<vùng>`. File được sửa: `pipeline/landmarks/*`, `data/raw/landmarks/<vùng>/*`, `data/preview/landmark_*`. Không sửa file pipeline khác: gửi hook cho main. Một Blender (khóa `data/work/.blender.lock`, `-t 3`), ảnh Commons giấy phép tự do (không Street View), D25 không chữ đọc được. Dừng ở ~60 lệnh, báo ngắn.

Danh sách kiểm:
1. `python pipeline/landmarks/inventory.py --region <vùng> --wikidata`; đọc `inventory.json`, sửa tay ưu tiên nếu cần (thêm danh sách tay kiểu `iconic_inventory.py` + dòng `CURATED`).
2. Ghi sớm danh sách nhà mình nhận (để agent mặt tiền bỏ qua).
3. Ảnh: `fetch_iconic_refs.py` (thêm `QUERY` cho từng node); xem tờ ảnh tổng; ghi số đo (cao, số tầng, màu, mái) vào `docs/research/landmarks.md` kèm nguồn, chỗ chưa chắc ghi `verify`.
4. Mỗi nhà 1 hàm trong `iconic.py` (hoặc file `iconic_<vùng>.py` cùng kiểu): `facade()` cho thân + chi tiết riêng (portico, vòm, tháp, cột, bậc). Chọn mặt chính bằng `front_edge`/`axis_frame` với hướng phố thật.
5. `build_iconic.py -- <Node ...>` → xem `data/preview/landmark_<Node>.png` + `iconic_cmp.py`; sửa tới khi khối, màu, mái, nhịp cửa khớp ảnh.
6. Ngân sách: ≤ ~15k tam giác/nhà thường, ≤ 45k nhà rất lớn; cả `landmarks.glb` < 15–20 MB (Draco).
7. Gửi main: tên node mới, id OSM để `zone.py` bỏ, dung lượng glb; cập nhật `_docs`, README này, HANDOFF.

## Công trình biểu tượng (2026-12-24)
```
python pipeline/landmarks/iconic_inventory.py                       # danh sách tay Hà Nội (không mạng)
python pipeline/landmarks/inventory.py --region ha-noi --wikidata   # kiểm kê chung (cache wikidata.json)
python pipeline/landmarks/fetch_iconic_refs.py                      # ảnh tham chiếu (cache)
mkdir data/work/.blender.lock && blender -b -t 3 --python pipeline/landmarks/build_iconic.py -- [--proc] [Node ...]; rmdir data/work/.blender.lock
python pipeline/landmarks/iconic_cmp.py
LANDMARKS_OUT=data/work/landmarks/landmarks.glb blender -b -t 3 --python pipeline/landmarks/build_landmarks.py   # bản đầy đủ thử, không đụng web/assets
```
Ba tầng: (1) mô hình cũ (Tháp Rùa, Thê Húc, Ngọc Sơn, Tháp Bút); (2) mô hình tay theo ảnh `iconic.py` (ưu tiên 1 Hà Nội); (3) tự động `procedural.py` cho mọi ưu tiên còn lại, vùng nào cũng chạy được. Hàm Cá Mập đã phá (OSM không còn) nên bỏ.

## Dựng kỹ công trình cho vùng mới (việc giao agent)
Đề bài mẫu (chép nguyên cho agent, thay `<id>`):
> Vùng `<id>`: dựng tay các công trình ưu tiên 1 trong `data/raw/landmarks/<id>/inventory.json`. Chỉ sửa `pipeline/landmarks/*`, `data/raw/landmarks/<id>/*`, `data/preview/landmark_*`; dựng vào `data/work/landmarks/`. Một Blender một lúc (khóa `data/work/.blender.lock`, `-t 3`), không GPU song song. Không Street View; ảnh Commons giấy phép tự do, ghi công. Không chữ đọc được (D25). Dừng ở ~60 lệnh và báo cáo.

Danh sách kiểm:
1. `python pipeline/landmarks/inventory.py --region <id> --wikidata` → xem ưu tiên 1; sửa tay bằng danh sách CURATED (file kiểu `iconic_inventory.py`, thêm vào `inventory.CURATED`).
2. Ghi sớm danh sách (agent khác bỏ qua các nhà này).
3. Ảnh: thêm `QUERY` cho node mới trong `fetch_iconic_refs.py` (hoặc bản theo vùng), chạy, xem tờ ảnh ghép trước khi dựng.
4. Mỗi nhà = 1 hàm trong `iconic.py` (hoặc file `<vùng>_iconic.py` cùng kiểu): `facade()` với số tầng/kiểu cửa/mái theo ảnh, rồi phần riêng (cột, vòm, tháp, bậc). Ghi hướng mặt chính + `verify` nếu đoán.
5. Một lượt Blender gộp: `build_iconic.py` → ảnh `landmark_<Node>.png` → `iconic_cmp.py`; sửa theo ảnh ghép tối đa 2 vòng.
6. Ngân sách: ≤ 20k tam giác/nhà (to hơn thì bớt cửa/cột), cả `landmarks.glb` < 15–20 MB (Draco).
7. Móc: danh sách node + id OSM để zone.py bỏ nhà trùng (`landmarks.dropIds`), `landmarks.nodes` trong `pipeline/regions/<id>.json`; gửi diff cho main.
8. Docs: `_docs/<file>.md`, README này, `docs/research/landmarks.md` (nguồn + giấy phép), 1 dòng HANDOFF.

## Vòng sửa 2 (2026-12-24)
- Lỗi mái đỏ lật khổng lồ = node `LM` (chân nhà cong, `roof:shape=gabled`): offset thu vào quá sâu lật ra ngoài. Sửa: `geom2d.safe_inset` + kẹp chiều cao mái (procedural + mansard của `iconic.facade`).
- Tầng tự động viết lại theo họ kiến trúc (xem `_docs/procedural.py.md`); ngân sách tam giác trong `build_landmarks.enforce_budget`.
- Ảnh tự do cho 4 nhà (Tháp Hòa Phong, Đền Bà Kiệu, Tòa án Tối cao, Bưu điện Lê Thạch) trong `data/raw/landmarks/refs/iconic/`, mô hình sửa theo ảnh.
- Chạy kiểm: `sh data/work/landmarks/run_check.sh` (chờ khoá Blender, ảnh kiểm 30 nhà, build thử, ghép sheet; log `data/work/landmarks/run_check.log`).
- Ship (main làm): `blender -b -t 3 --python pipeline/landmarks/build_landmarks.py` rồi chép sang `web/assets/regions/ha-noi/features/landmarks.glb`.

## Vòng 3 (2026-12-25): 4 mô hình điểm, LOD, texture nhỏ
- `iconic_points.py` (file mới): Tượng đài Lý Thái Tổ, Đài Lê Thái Tổ, Nhà 48 Hàng Ngang, Chùa Lý Triều Quốc Sư (OSM chỉ có điểm). Bệ tượng `w704153598` và lô nhà ống `w1510707032` vào kiểm kê (`iconic_inventory.py` → `inventory.py --region ha-noi --wikidata`) → zone.py bỏ 2 hộp → main dựng lại ô.
- `build_landmarks.py`: `make_lod` (`<Node>_LOD0` / `<Node>_LOD1`, LOD1 ~25 % tam giác) + `tex_cap` → `bl_common.shrink_images` (512 px, mặt Tháp Rùa 768, normal 256). Web: `web/src/main.js` `landmarkLods()` (THREE.LOD, LOD1 từ 180 m).
- Chạy: `sh data/work/landmarks/run_r3.sh [iconic|full]` (giữ khóa Blender, ra `data/work/landmarks/landmarks.glb`); thử web: `sh data/work/landmarks/web_lod_test.sh` (bản sao web/ trỏ glb thử, khóa GPU, --fpscap).
- Ship (main): chép `data/work/landmarks/landmarks.glb` → `web/assets/landmarks.glb` + `web/assets/regions/ha-noi/features/landmarks.glb`, `write_manifest`, dựng lại ô chứa 2 way mới bỏ.

## Vòng 3 - đã ship (2026-12-25 14:47)
Thử LOD (`data/work/landmarks/web_lod_test2.log`): 76 cặp `_LOD0/_LOD1`, cấp xa 70-72, tam giác mỗi khung 3,14-3,18 triệu (bản cũ 3,21 triệu), không lỗi trang → main đã chép `data/work/landmarks/landmarks.glb` (9,26 MB) vào `web/assets/landmarks.glb` và chạy `write_manifest`. Bản trước lưu ở `data/work/landmarks/landmarks_r2_shipped.glb`. `web/assets/regions/ha-noi/features/landmarks.glb` được `build_city.tile_features` chép lại khi dựng (so sha). Lần dựng lại ép toàn vùng chạy từ 14:48 (`data/work/rebuild_1224/run.sh`) sẽ chép file này và bỏ 2 hộp OSM (w704153598, w1510707032).

## Nhà hát Lớn + Metropole (2026-12-29)
- Metropole từng hiện là khối kính tối: kiểm kê vùng chỉ có id `site` (landuse `w1582903175`), nên `zone.py` giữ hộp tile `w37933426` (cả khối, Google cao 21 m) phủ mô hình tay. `inventory.py` nay mở rộng `site` thành mọi way nhà nằm trong (như `iconic_inventory.main()`); `data/raw/landmarks/ha-noi/inventory.json` đã chạy lại (chỉ Metropole đổi). Cần main dựng lại ô chứa khu Metropole.
- Mô hình mới ở 2 file riêng (`iconic_nhahatlon.py`, `iconic_metropole.py`); dựng thử, ảnh so, số đo: `data/work/lm_opera_1229/README.md`.
