# Texture sources (CC0)

Cập nhật: 2026-12-18

Poly Haven (`dl.polyhaven.org`) trả HTTP 503 suốt ngày 2026-12-17 (API `api.polyhaven.com` vẫn chạy, file CDN thì không) → dùng **ambientCG** (CC0, https://ambientcg.com) làm nguồn chính. Poly Haven có thể thử lại sau (xem `verify` bên dưới). Tải bằng `pipeline/fetch_textures.py` (zip `https://ambientcg.com/get?file=<ID>_1K-JPG.zip`, lấy `_Color.jpg` + `_NormalGL.jpg`), cache `data/raw/textures/<alias>/{diff,nor}.jpg`. Bước `tex` của `build_city.py` thu nhỏ còn 1024 (tường, nhựa đường, vỉa hè) hoặc 512 (còn lại) → `data/work/tex/`.

| alias | ambientCG ID | dùng cho |
|---|---|---|
| wall_a | Plaster001 | tường trát (nhuộm màu bằng vertex color: vàng/kem/trắng/xám) |
| wall_b | Plaster004 | tường trát |
| wall_c | PaintedPlaster017 | tường sơn |
| wall_d | Plaster007 | tường trát |
| roof_flat | Concrete034 | mái bê tông phẳng |
| roof_tile | RoofingTiles013A | mái ngói (nhà nhỏ) |
| roof_tin | CorrugatedSteel009 | mái tôn |
| asphalt | Asphalt031 | mặt đường |
| pavement | PavingStones130 | nền / vỉa hè / lề đường / lối đi |
| grass | Grass001 | cỏ công viên |
| stone | PavingStones136 | kè đá quanh hồ, đảo |
| shutter | CorrugatedSteel007A | cửa cuốn + cửa chớp |

- `leaf.png` (lá cây, thẻ alpha): tự vẽ bằng thuật toán trong `build_city.py` (`step_tex`), không dùng nguồn ngoài → không có bản quyền.
- Ghi công trong game: "Textures: ambientCG.com (CC0)" (có trong `manifest.json`).
- `verify`: nếu Poly Haven CDN lên lại, có thể đổi sang bộ ảnh Poly Haven (ví dụ `yellow_plaster`, `beige_wall_001`, `clay_roof_tiles_02`) — chỉ cần thay file trong `data/raw/textures/<alias>/` rồi `--force tex export`.

## Vòng 2 (2026-12-18, SPEC D15): bộ chi tiết + vết bẩn

Poly Haven CDN (`dl.polyhaven.org`) thử lại 2026-12-18: vẫn HTTP 503 (API `api.polyhaven.com` trả URL bình thường, file thì không) → vẫn chỉ dùng ambientCG. Không có nguồn ảnh mới nào được tải; mọi texture mới **tự vẽ bằng thuật toán** (numpy trong Blender, `pipeline/texgen.py`) từ các ảnh ambientCG đã có làm nền → không có bản quyền ngoài CC0 ở trên.

| Texture sinh ra (`data/work/tex/`) | Nền ambientCG | Nội dung |
|---|---|---|
| `wallwin_a`, `wallwin_b` (`_diff/_nor.jpg`, 1024²) | wall_a (Plaster001), wall_c (PaintedPlaster017) | ô tường 6,0 m × 6,6 m = 2 gian × 2 tầng: cửa kính/cửa chớp/ban công/máy lạnh/song sắt, vệt nước dưới bậu cửa, bong sơn, rêu; normal sinh từ bản đồ độ cao |
| `wallbay` (`_diff/_nor.jpg`, 512²) | wall_b (Plaster004) | ô tường 1 gian × 1 tầng không cửa (cửa là sprite trong atlas): vệt ố, bong sơn gần cột, rêu; texel sạch ở (0,065; 0,5) cho gờ/cột |
| `roofcl` (`_diff/_nor.jpg`, 1024², 16 m) | roof_flat (Concrete034) | mái bê tông + bồn nước inox/nhựa, mảng tôn, hộp thang, máy nước nóng mặt trời, vệt ẩm |
| `rooftin2_diff.jpg` | roof_tin (CorrugatedSteel009) | mái tôn thêm vệt rỉ |
| `detail_atlas.png` + `atlas.json` (2048², RGBA) | không | 65 sprite: biển hiệu 16 chữ Việt chung chung ("Cà phê", "Tạp hóa", "Bánh mì", "Lưu niệm", "Phở bò", "Quần áo", "Giặt là", "Nhà nghỉ", "Hiệu thuốc", "Cắt tóc", "Bún chả", "Trà đá", "Sửa xe", "Điện thoại", "Nhà hàng", "Kem tươi") + 6 biển dọc, cửa cuốn, cửa sắt xếp, nội thất cửa hàng, cửa sổ, chuồng cọp, máy lạnh, chậu cây, dây phơi đồ, mái hiên, tôn, bồn nước, máy nước nóng, lan can, khối trắng |

Chữ trên biển: đường viền glyph của font **Inter** (SIL Open Font License 1.1, đi kèm Blender: `<blender>/4.5/datafiles/fonts/Inter.woff2`) → tam giác → numpy raster → ảnh; chỉ ảnh chữ được đưa vào game, không phát hành file font. Biển hiệu **không** có tên thương hiệu/cửa hàng thật.

## Cỏ / nền đất cho shader web (2026-12-18)

Tất cả CC0 từ ambientCG (tải bằng `pipeline/fetch_textures.py`, 1K JPG; ssl mặc định; Poly Haven CDN không thử lại vì đã 503 hai lần). Xuất cho web vào `web/assets/ground/` (`export_web_ground`).

| File web | ambientCG | Vai trò |
|---|---|---|
| `grass_a.jpg` + `grass_a_nor.jpg` | Grass004 | cỏ xanh chính (2 tỉ lệ + normal chi tiết) |
| `grass_b.jpg` | Grass001 (= `grass` của thành phố) | cỏ xanh sẫm, trộn theo mảng để bớt lặp |
| `grass_dry.jpg` | Grass003 | cỏ khô/úa (mảng vàng nâu) |
| `dirt.jpg` | Ground037 | đất rêu / mảng đất trần, đất ẩm sát nước |

Đã xem thử và không dùng: Grass002, 005, 006, 007, 008 (quá xanh đều, giống sân golf), Ground048 (đất tối), Ground054 (cát), Ground068. Texture lá cỏ **không** dùng ảnh: lá cỏ là hình học thủ tục (`web/src/grass.js`). Ghi công trong game đã có "ambientCG (CC0)".

## Ảnh nhìn gần `neartex` (2026-12-31, chưa dùng trong game)

Tất cả ambientCG, CC0 1.0, bản 1K-JPG, tải bằng `web/tools/neartex_pack.py` (`https://ambientcg.com/view?id=<ID>`).

| ambientCG ID | Vai trò | Giấy phép |
|---|---|---|
| PavingStones112, PavingStones136 | gạch vỉa hè bê tông | CC0 |
| PavingStones111, PavingStones092 | đá / gạch đỏ ven hồ | CC0 |
| Granite005A | đá kê vỉa | CC0 |
| Planks023A | vân gỗ cửa, cửa chớp | CC0 |
| Road015C | nhựa đường nứt, vá | CC0 |
| Leaking012C, Leaking013C, PaintedPlaster013 | mặt nạ vệt mưa, đốm, tróc sơn | CC0 |
