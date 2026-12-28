# facade_ref.py

Cập nhật: 2026-12-24

**Mục đích**: dựng dữ liệu tham chiếu mặt tiền từng nhà cho hàng nhà đầu quanh Hồ Gươm (≤ 115 m từ bờ) và mặt các phố chính (≤ 26 m từ tim đường: Đinh Tiên Hoàng, Lê Thái Tổ, Hàng Khay, Tràng Tiền, Lê Lai, Hàng Dầu, Cầu Gỗ, Hàng Gai, Hàng Bông, Bảo Khánh, Lương Văn Can, Hàng Bài, Ngô Quyền, Lý Thái Tổ, Lê Thạch, Hàng Trống, Nhà Thờ, Chân Cầm, Hàng Da, Hàng Đào, Hàng Bạc, Lò Sũ, Bà Triệu, Tràng Thi, Đinh Lễ, Hai Bà Trưng).

## Chạy
`PYTHONHASHSEED=0 python pipeline/facade_ref.py [--region ha-noi] [--offline] [--thumbs 30]` → `data/raw/facades/ha-noi.json` (+ `cache/` JSON API, `thumbs/` ảnh nhỏ 640 px). Chạy lại = tiếp từ cache (ghi nguyên tử). Log: `data/raw/facades/run.log`.

## Bản đồ
- `load(region)`: đọc bản chụp OSM `data/raw/osm/<region>/base_*/` (buildings/water/highways), toạ độ mét quanh hồ (`xy`). Id nhà = id way; relation = id*10+k (như `osmdata.load_buildings`).
- `landmark_ids()`: id trong `data/raw/landmarks/inventory.json` (w123 → 123, r123 → 1230..1239) → BỎ QUA.
- `classify(...)`: luật theo thứ tự: đền/chùa → `temple`; mall; `building:architecture`/Wikidata P149 → Pháp/Đông Dương; tên "tập thể" → `soviet_block`; `start_date<1955`/heritage → Pháp (office/villa/shophouse theo diện tích); ≥ 9 tầng → `modern_tower`; tên khách sạn/ngân hàng/tòa nhà hoặc POI hotel/office/glass → hiện đại; chung cư 1955–1990 → tập thể; phố khu Pháp + diện tích → `french_office`/`french_shophouse`; phố cổ ≤ 2 tầng → `old_house`; còn lại `tube_shop` (nhà ống xây lại 1990–2010).
- `facade_fields(...)`: màu (OSM `building:colour` 0,9, else bảng màu theo kiểu 0,3), mái, kiểu cửa, đầu cửa (vòm/phẳng), màu chớp, tầng trệt (dãy vòm / kính / quán ăn / cửa cuốn / cửa gỗ, theo POI khi có), số gian (mặt tiền / bề rộng gian), ban công, mật độ biển, số tầng.
- Mỗi trường `{"v", "src", "conf"}`. Ảnh Commons (CC/PD) trong 45 m gắn vào nhà (`conf 0.2`: vị trí máy ảnh, không phải chắc chắn chụp nhà đó).

## Nguồn
OSM (ODbL), POI `data/raw/poi/<region>.json`, Wikidata wbgetentities (CC0), Commons geosearch + imageinfo extmetadata (giấy phép từng ảnh). Không Street View, không Mapillary. UA chung, 4 s/lần gọi, theo Retry-After khi 429.

## Liên quan
pipeline/facadestyle.py (đọc file kết quả), docs/research/facades.md, web/src/frenchfacade.js.

## Được dùng bởi
pipeline/facadestyle.py (`landmark_ids`, file JSON).

## Chung mọi vùng (2026-12-24 18:40) <!-- facades-r2 -->
- `python pipeline/facade_ref.py --region <id> [--offline] [--thumbs N] [--out path]`. Gốc toạ độ từ `pipeline/regions/<id>.json` (`origin`), nước từ khoá `country` hoặc bảng `COUNTRY_BOX` (VN trước LA/KH vì hộp chồng nhau).
- Vùng: nhà ≤ 26 m từ đường có tên thuộc `ROAD_CLASSES` (bỏ ngõ/ngách/hẻm/kiệt theo `ALLEY[country]`) hoặc ≤ 115 m từ mặt nước ≥ 30 000 m². Không còn danh sách phố Hà Nội.
- Khu phố: `quarter` = "planned" khi phân vị 75 % diện tích hàng nhà mặt phố ≥ 110 m² (khu Pháp lô to), còn lại "old"; thay `FRENCH_Q/OLD_Q`. Vòm trệt: nhà Pháp ≤ 80 m từ mặt nước, mặt tiền > 20 m.
- Bộ mặt tiền theo nước: `KITS` (VN/LA/KH: colonial french, shophouse tube; nước khác: không bộ → nhà cổ/hiện đại). Ghi vào `meta.kits`, `meta.country`, `meta.zone.quarters`; mỗi bản ghi thêm `quarter`.
- Lưới ảnh Commons neo theo gốc (bội số 300 m) → cache ổn định khi vùng đổi. Sửa lỗi Commons trả `extmetadata: []`.
- So với bản cũ (data/work/facades/ha-noi.v1.json, giữ nguyên ở data/raw/facades/ha-noi.json): bản chung data/work/facades/ha-noi.v2.json có vùng 4 829 nhà (cũ 1 611, vì lấy mọi phố chính có tên), trên 1 574 nhà chung 95,9 % cùng kiểu (khác chủ yếu tube→french_shophouse 51); 21 nhà cũ nay bị bỏ vì kiểm kê công trình của vùng (data/raw/landmarks/ha-noi/inventory.json). Main chọn có thay file thật không (vùng to hơn = nhiều lô có bộ nhà phố hơn).

## Trường cửa hàng tuỳ chọn (2026-12-28) <!-- shopfront-1228 -->
Script này KHÔNG sinh balcony (kiểu mới), shutter, awning, signage (kiểu mới), shop, `*_colour`, levels từ ảnh: chúng được điền sau từ ảnh phố (Mapillary) vào `data/raw/facades/<region>.json`; `facadestyle.field/shop_spec` đọc và kiểm. Chạy lại script sẽ ghi đè file: gộp lại trường điền tay (hoặc điền sang file riêng rồi gộp). Schema: `data/work/shops_1228/README.md`.
