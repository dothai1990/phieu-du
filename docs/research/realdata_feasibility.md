# Dữ liệu thật cho nhà: chiều cao, cửa hàng, mặt tiền — khảo sát khả thi

Cập nhật: 2026-12-23. Chỉ đọc dữ liệu + thử nghiệm, KHÔNG đổi game. Mã + cache + kết quả: `experiments/realdata/` (cache `cache/`, kết quả `out/`). Chạy lại: `s01_segment.py` → `s02_overture.py` → `s04_overpass.py` → `s06_ms.py` → `s09_gba_read.py` → `s07_analyze.py` → `s12_heights.py` → `s13_render.py` (mỗi bước có cache, chạy lại được).

## 1. Đoạn thử nghiệm
Phố Đinh Tiên Hoàng, **phía đông** (bên không giáp hồ), từ ngã tư Tràng Tiền (north ≈ −400 m so với tâm hồ) đến Hàng Dầu / Lò Sũ (north ≈ +345 m): ~745 m phố. Bbox tải dữ liệu: 21.0250,105.8520 – 21.0325,105.8570.

Phát hiện quan trọng: **OSM chỉ có 10 toà nhà chạm vành đai 25 m mặt phố** (tập A) + 27 toà ở hàng thứ hai trong 60 m (tập B). Lý do thật: đoạn giữa (north 0–170) là công viên/quảng trường, đoạn nam là khối lớn (Bưu điện, Trung tâm Triển lãm); nhà phố ống chỉ có ở hai cụm: nam (Tràng Tiền–Bưu điện) và bắc (Hàng Dầu–Lò Sũ–Nhà hát Múa rối). Không có đoạn 300–400 m liên tục toàn nhà ống ở phố này; muốn thử trên nhà ống dày hơn nên chọn Hàng Khay / Lê Thái Tổ (hỏi anh).

- Tập A (10, mặt phố): 700853410, 704153620 (Bưu điện TT), 704153626, 910882952, 1114720167, 1117172698, 1117172704, 1117172706, 1190941789 (Nhà hát Múa rối nước), 1582903270 (Trung tâm Triển lãm).
- Tập B (27): danh sách trong `out/segment.json` (cột `set`), bảng từng nhà `out/houses.csv`, `out/heights.csv`.
- Ảnh so sánh chiều cao: `out/compare_heights.png` (trái = luật đoán D4 hiện tại, phải = theo dữ liệu).

## 2. Chiều cao (37 nhà = A+B)
| Nguồn | Phủ trên đoạn | Ghi chú |
|---|---|---|
| Hiện tại (zone.py D4) | 37/37 nhưng **34 là đoán theo seed** (3 theo thẻ OSM) | chỉ 3 nhà (8 %) có số thật |
| OSM `height`/`building:levels` | 3/37 (8 %); tập A 2/10 | Toàn khu trước đây 2,3 % (osm-coverage.md) |
| Overture Buildings (bản 2026-12-16.0) | khớp hình 36/37 (IoU ≥ 0,5) nhưng **chỉ 1 nhà có height/floors**, và nguồn của cả 36 là chính OSM | Overture không thêm gì cho nhà ở khu này; trong bbox: 684 nhà, 453 từ OSM, 184 Google, 47 Microsoft; chỉ 54 nhà (cùng nguồn OSM) có height/floors |
| Microsoft GlobalML | 349 nhà trong bbox, `height = -1` cả 349 | **không có độ cao** ở Việt Nam |
| **GlobalBuildingAtlas LoD1 (TUM, 3×3 m, nguồn ảnh PlanetScope)** | **25/37 (68 %)** khớp hình (IoU ≥ 0,4); các nhà không khớp là mảnh OSM rất nhỏ (< 100 m²) hoặc lệch hình | 326 nhà trong bbox, trung bình 10,2 m |
| Google Open Buildings 2.5D Temporal (2023, 4 m) | Việt Nam nằm trong danh sách phủ; ô GeoTIFF 0,5 m công khai trên GCS `open-buildings-temporal-data` (không cần Earth Engine) | em **chưa đọc được cửa sổ** (ô 1,6 GB, đọc qua Range bị treo; rasterio/curl bị lỗi thu hồi chứng chỉ schannel). `verify` |
| Copernicus GLO-30 DSM | 30 m | quá thô cho từng nhà, bỏ |

So GBA với luật đoán hiện tại (25 nhà khớp): GBA trung bình 10,7 m, ta 13,4 m, lệch tuyệt đối trung bình **4,7 m** (≈ 1,4 tầng). Nhà ống nhỏ: GBA 5–10 m, luật ta cho 10–17 m, tức luật đoán **nghiêng cao** so với GBA ở nhà nhỏ; nhà lớn thì ngược (Bưu điện: GBA 26 m, ta 20,4 m).
Kiểm chứng duy nhất: Trung tâm Triển lãm OSM `height=17` vs GBA 18,2 m (khớp trong 1,2 m); nhà 910882952 OSM 5 tầng (17,1 m) vs GBA 26 m (lệch +9 m — có thể là khối có tháp/phần cao). Chỉ 2–3 điểm thật nên **chưa đủ để nói GBA chính xác**; GBA ở nhà nhỏ có thể bị thấp (độ phân giải 3 m, sai số lớn ở nhà thấp; xem bài báo ESSD, `verify`). Cần 20–30 nhà có số tầng đã biết (ảnh Wikimedia/tham chiếu `data/raw/buildings/refs`, hoặc đếm từ Mapillary) để định mức hiệu chỉnh trước khi áp dụng toàn khu.

Giấy phép:
- OSM: ODbL (ghi công + share-alike cho dữ liệu dẫn xuất — game đã ghi). Overture buildings: phần OSM giữ ODbL, Google/Microsoft theo giấy phép từng nguồn (`verify`).
- GBA LoD1: README Hugging Face ghi **CC BY-NC 4.0** (phi thương mại). Game hiện là dự án cá nhân/không bán nên dùng được, nhưng nếu sau này thương mại hoá thì phải bỏ hoặc xin phép. `verify` trang mediaTUM / source.coop.
- Google Temporal: CC BY-4.0 hoặc ODbL (tuỳ chọn).

Truy cập GBA: parquet theo ô 5° trên source.coop, `s3://us-west-2.opendata.source.coop/tge-labs/globalbuildingatlas-lod1/e105_n25_e110_n20.parquet` (1,67 GB, 21,4 triệu nhà, đã sắp theo không gian). Đọc ẩn danh bằng `pyarrow.fs.S3FileSystem(anonymous=True)` + lọc `bbox`: bbox 600×800 m mất **11 giây**, không cần tải cả file. Cột `height` (m), `var` (độ lệch), `source`. Cùng cách đọc Overture (`s3://overturemaps-us-west-2/release/<ver>/theme=…`), không cần duckdb/httpfs (extension duckdb bị chặn tải).

## 3. Cửa hàng / POI
| Chỉ số (37 nhà, tập A = 10) | OSM | Overture Places |
|---|---|---|
| POI có tên trong bbox | 237 (shop/amenity/craft/office/tourism có tên) | 2.764 (97 % nguồn Meta/Facebook) |
| Nhà có ≥ 1 POI có tên (≤ 5 m tới hình nhà) | 8/37 (22 %); A: 5/10 | 14/37 (38 %); A: 8/10 |
| Số POI có tên rơi vào các nhà này | 25 | 81 |
| Nhà có POI ở **cả hai** nguồn | 5 | |
| Nhà có ít nhất 1 nguồn | **17/37 (46 %)**; A 8–9/10 | |

- Đồng thuận trên cả bbox: 117/237 POI OSM (49 %) có POI Overture trùng tên (so khớp tên bỏ dấu, ≤ 40 m); chiều ngược lại chỉ 135/2.764 (5 %) — Overture phần lớn là trang Facebook/dịch vụ tại nhà, nhiễu cao.
- Độ tin cậy Overture: `confidence` trung bình 0,51; ≥ 0,8 chỉ 453 điểm (16 %). Ví dụ tập A có "Vệ sinh máy giặt tại Hoàn Kiếm" (0,66) trong Bưu điện. Trạng thái hoạt động gần như trống (`operating_status` có ở 4/2764).
- Độ mới: OSM có dấu thời gian sửa cuối — 49 % POI sửa từ 2024 trở lại, 51 % cũ hơn (2010–2023); `check_date` chỉ ở 16 điểm (7 %). Overture `update_time` toàn là ngày chụp bản phát hành (2026), **không dùng được để đo độ mới**.
- Gán cho nhà: tọa độ POI thường là điểm trong toà lớn (Bưu điện 704153620 có 10+ POI trong cùng một hình) → "nhà nào là quán gì" chỉ có nghĩa với nhà ống nhỏ; với toà lớn chỉ biết "toà nhà có những chức năng này", không biết căn nào ở mặt phố. `addr:housenumber` OSM đã tải nhưng rất ít nhà có.
- Bảng nhà → cửa hàng: `out/houses.csv` (cột `osm_pois`, `ov_pois`), chi tiết POI `out/pois_in_segment.json`.
- Giấy phép: OSM ODbL; Overture Places CDLA-Permissive-2.0 (và Apache 2.0 cho một số nguồn) `verify`; trang Meta bên trong có điều khoản riêng `verify`.

## 4. Ảnh đường phố
- **Mapillary**: `MAPILLARY_TOKEN` không có; không gọi được (`graph.mapillary.com/images?bbox=…` trả "Invalid OAuth 2.0 Access Token", mã 190) → CHẶN. Token miễn phí (client token tạo ở mapillary.com/dashboard/developers) sẽ cho: danh sách ảnh theo bbox (id, `captured_at`, `compass_angle`, URL thumb 2048 px), chuỗi ảnh, vector tile phủ sóng, ảnh gắn CC BY-SA 4.0. Chưa biết độ phủ tại đoạn này (`verify` sau khi có token).
- **Panoramax** (api.panoramax.xyz): 3 ảnh trong bbox, đều 2025-07-26 14:44 UTC = 21:44 giờ địa phương (đêm), CC-BY-SA 4.0 → không dùng được cho mặt tiền.
- **KartaView**: `api.openstreetcam.org` lỗi chứng chỉ (CN không khớp); `api.kartaview.org/2.0/photo` trả "Restricted access" (400) → cần tìm endpoint/khoá khác. `verify`.
- Google Street View: không dùng (điều khoản).
- Dù có ảnh: biến ảnh thành mặt tiền cho game là việc CV (nắn phối cảnh, tách từng căn, đọc số tầng/màu) — lớn, độ rủi ro cao; không cần để dùng ảnh làm tham chiếu thủ công.

## 5. Thử nghiệm
Đã làm: bảng so chiều cao từng nhà (`out/heights.csv`), ảnh so sánh (`out/compare_heights.png`), bảng nhà → POI (`out/houses.csv`). Không dựng Blender, không đưa chữ vào game.

## 6. Khuyến nghị
1. **Chiều cao**: ưu tiên OSM tag (như D4) → nếu không có và nhà khớp GBA (IoU ≥ 0,4, ~2/3 nhà) dùng GBA, làm tròn ra số tầng (`(h−0,6)/3,3`) và **kẹp** trong khoảng hợp lý theo diện tích (nhà ống ≥ 3 tầng) → còn lại giữ luật đoán. Trước khi bật: đo GBA với 20–30 nhà có số tầng biết, rồi chọn hệ số hiệu chỉnh cho nhà nhỏ. Điều kiện: chấp nhận CC BY-NC (game phi thương mại) và ghi công TUM. Cách gắn: file bên cạnh `data/raw/heights/ha-noi.json` {osm_id: {h, src}} đọc trong `zone.levels_of`, không phụ thuộc mạng lúc dựng.
   Overture Buildings và Microsoft: **bỏ** (không thêm chiều cao ở Việt Nam, Overture chỉ lặp lại OSM).
2. **Cửa hàng**: dùng POI OSM làm nền (có tên + ngành, mới hơn, sạch hơn); Overture chỉ thêm khi `confidence ≥ 0,8` và không phải trang Meta (khoảng 16 %). Chỉ gán cho nhà khi nhà nhỏ (≤ 300 m², ≤ 2 POI) — toà lớn bỏ.
3. **Mặt tiền**: giữ thủ tục (D23). Ảnh thật chỉ thêm khi có token Mapillary và anh muốn chọn tay cho vài phố; không thử tự động.
4. **Tương tác D25** ("không chữ đọc được, không lộ ngành nghề, trừ chỗ có dữ liệu kiểm chứng"): dữ liệu POI không thay đổi quy tắc chữ — tên cửa hàng KHÔNG được vẽ. Cái dùng được mà không phạm D25: (a) chiều cao thật, (b) *phân loại dùng chung* (mặt tiền kính vs cửa cuốn vs quán mở, hàng ăn có mái che) lấy từ nhóm ngành rộng (ăn uống / bán lẻ / khách sạn / dịch vụ) mà không lộ nghề cụ thể. Nếu anh muốn "có dữ liệu = vẽ ngành", cần sửa D25 thành "kiểm chứng = có ≥ 2 nguồn trùng (OSM + Overture conf ≥ 0,8 ≤ 40 m)" — trong bbox này chỉ ~49 % POI OSM đạt, nên đa số nhà vẫn "điển hình".
5. Ghi công: thêm TUM GlobalBuildingAtlas (nếu dùng), OSM (đã có); Overture nếu dùng Places.

## 7. Ước lượng công sức mở rộng toàn khu (7.4k nhà)
| Việc | Công sức | Ghi chú |
|---|---|---|
| GBA heights toàn bbox 1,5 km → sidecar JSON, khớp IoU, kẹp, hiệu chỉnh + kiểm 30 nhà | 1 ngày | đọc ~1–2 phút/bbox, cache sẵn; cần nhập tay 30 nhà chuẩn |
| Nối vào zone.levels_of + dựng lại city/tile + review ảnh | 0,5–1 ngày | đụng pipeline (ngoài phạm vi này) |
| POI OSM → nhà + nhóm ngành rộng → biến thể mặt tiền | 1–2 ngày | nhà ống nhỏ; cần thêm biến thể cửa trong kit |
| Overture lọc + hợp nhất | 0,5 ngày | giá trị thấp |
| Mapillary (có token): thu ảnh + chọn tay mặt tiền vài phố | 1 ngày thu, nhiều ngày tạo | tự động hoá: không khuyến nghị |

## 8. Chặn / việc mở
- Phố Đinh Tiên Hoàng đông ít nhà ống thật; chưa chứng minh độ chính xác GBA nhà nhỏ (chỉ 2–3 điểm tham chiếu).
- Google 2.5D Temporal: chưa đọc được cửa sổ (ô 1,6 GB; thử bằng rasterio file-like bị treo, GDAL vsicurl lỗi schannel thu hồi chứng chỉ). Cách thử tiếp: `gdal_translate /vsicurl/…` bằng GDAL hệ thống với `--config GDAL_HTTP_...`, hoặc tải Range thủ công bằng urllib + `tifffile` (xem `experiments/realdata/s11_gt_read.py`).
- Mapillary token; KartaView endpoint.
- Giấy phép cuối (GBA NC; Overture Places) cần xác nhận lại trên trang chính.

Nguồn: Overture release liệt kê `overturemaps-us-west-2.s3.amazonaws.com/?prefix=release/`; GBA https://essd.copernicus.org/articles/17/6647/2025/ , https://huggingface.co/datasets/vitrobot/GBA.LoD1 , https://source.coop/tge-labs/globalbuildingatlas-lod1 ; Google https://sites.research.google/gr/open-buildings/temporal/ , https://storage.googleapis.com/storage/v1/b/open-buildings-data/o ; Microsoft `https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv` (quadkey 132210112, bản 2026-02-03); Panoramax https://api.panoramax.xyz/api/search ; OSM Overpass (dữ liệu 2026-12-23T03:55Z).

---

# Vòng 2 (2026-12-23): đo ĐỘ CHÍNH XÁC chiều cao, POI → mặt tiền, geocoder

Mã: `experiments/realdata/s14`–`s22`, `s17b`, `evallib.py` (mỗi bước có cache; log `out/v2_eval.log`, `out/s16.log`). Cache (git-ignore, ~1,8 GB): `cache/gt_tile/tile_Vr9AytLJtkk.tif` (ô Google 1,6 GB, tải bằng logic `pipeline/fetch_chunked.py`, ~20 phút, tiếp tục được), `cache/gt_full_window.npy` (cửa sổ bbox game), `cache/gba_full.json`, `cache/overture_places_full.json`, `cache/osm_pois_full.json`, `cache/geocode.json`. Bảng từng nhà: `out/v2_table.csv`, kết quả: `out/v2_eval.json`, `out/v2_combo.json`.

## R2.1 Bộ chuẩn (ground truth)
- Bbox game 21.0215,105.8455–21.0355,105.8585: **7.293 nhà** OSM (`building=*`). Có số thật: **157** (143 `building:levels`, 14 `height`; tức 2,2 %, ít hơn ước 173 vì em chỉ lấy way, bỏ `building:part` và quan hệ).
- Quy tắc chuẩn: `height` (m) nếu có, nếu không `levels × 3,3 + 0,6` (đúng quy ước D4 của game; không cộng thêm "tầng trệt cao hơn" vì chưa có cách kiểm). Số tầng của nhà dự đoán = `max(1, round((h − 0,6)/3,3))`.
- Chia 70/30 theo băm id: 115 huấn luyện / 42 kiểm chứng. Vì mẫu nhỏ, em báo thêm **CV 5 lần × 20 lượt** trên cả 157 (số ổn định hơn).
- **Hạn chế quan trọng**: nhà có thẻ tầng là nhà lớn/nổi bật hơn nhà thường. Nhóm "nhỏ" (< 150 m²) của bộ chuẩn có diện tích trung vị 76 m², còn cả khu là 35 m² (hơn 6.000 nhà là mảnh OSM rất nhỏ). Số liệu cho "nhà ống mảnh nhỏ" vì thế **chưa kiểm được thật**; thẻ tầng của người đóng góp cũng có thể sai ±1 tầng.

## R2.2 Kết quả (MAE = sai số tuyệt đối trung bình; tầng = làm tròn như game; "±1" = % nhà lệch ≤ 1 tầng)
**Kiểm chứng 30 % giữ riêng (n = 42):**
| Nguồn | n | MAE (m) | MAE (tầng) | ±1 tầng | thiên lệch (m) |
|---|---|---|---|---|---|
| Luật đoán hiện tại (zone.py) | 42 | 10,46 | 3,17 | 29 % | −1,6 |
| GBA LoD1 hiệu chỉnh | 40 | 5,66 | 1,70 | 70 % | −0,8 |
| Google 2.5D thô | 37 | 4,71 | 1,38 | 73 % | +2,6 |
| Google 2.5D hiệu chỉnh | 37 | 4,69 | 1,35 | 65 % | −0,3 |
| **Combo** (Google/GBA hiệu chỉnh, còn lại đoán) | 42 | **4,60** | **1,33** | **69 %** | +0,4 |

**CV 5 lần × 20 (n = 157, ổn định hơn):**
| Nguồn | MAE (m) | MAE (tầng) | ±1 tầng |
|---|---|---|---|
| Đoán hiện tại | 9,98 | 3,01 | 32 % |
| GBA hiệu chỉnh (147 nhà khớp) | 6,40 | 1,93 | 64 % |
| Google hiệu chỉnh (137 nhà) | 5,12 | 1,53 | 66 % |
| Google + GBA (hồi quy chung, 129 nhà) | 5,19 | 1,53 | 65 % |
| **Combo (OSM-less, nguồn tốt nhất có sẵn, thiếu thì đoán)** | **5,04** | **1,49** | **66 %** |

Số thô trên toàn 157 nhà (chưa hiệu chỉnh): Google MAE 5,98 m (thiên lệch +3,3), GBA 7,25 m (+2,5), đoán 9,98 m (−1,9). Theo cỡ nhà, combo CV: nhỏ MAE 4,0 m / 78 % ±1 tầng; vừa 4,1 m / 74 %; **lớn 6,9 m / 48 %** (nhà lớn là chỗ yếu: Google thiên cao +6,9 m, tháp/podium). Luật đoán hiện tại theo cỡ: nhỏ 6,2 m (50 %), vừa 9,2 m (20 %), lớn 14,3 m (23 %).

**Kết luận**: dữ liệu thật giảm sai số **một nửa** (10 m → 5 m; 3,0 → 1,5 tầng) và tăng tỉ lệ đúng ±1 tầng từ ~1/3 lên ~2/3. Google 2.5D **tốt hơn GBA** (5,1 vs 6,4 m), và khi đã có Google thì GBA không thêm gì (hệ số GBA trong hồi quy chung chỉ 0,05). Vẫn còn sai trung bình ~1,5 tầng, nên đây là "gần đúng hơn nhiều" chứ không phải "đúng từng căn" (khớp D25: nhà ở mức điển hình).

## R2.3 Công thức hiệu chỉnh (trên bộ 157, `out/v2_eval.json`)
- **Google**: `h = 1,81 + 0,80 × g` (g = trung vị `building_height` các pixel trong hình nhà có `building_presence ≥ 0,5`; cần `mean presence ≥ 0,3`). Fit train: 1,88 + 0,79 g.
- GBA: `h = 0,56 + 0,76 × gba_h` (khớp IoU ≥ 0,4). Chỉ dùng làm dự phòng ngoài vùng Google.
- Cả hai: `h = 1,69 + 0,754 g + 0,053 gba` (≈ chỉ Google).
- Kẹp: `h ≥ 7,2 m (2 tầng)`, `h ≤ 120`. Nguyên tắc: nhà thấp bị đo cao (Google/GBA ở nhà 1–3 tầng cao hơn thật 3–6 m: pixel 4 m trộn mái nhà kế bên), nhà rất cao bị đo thấp → hệ số 0,8 co về giữa. Công thức hiệu chỉnh theo cỡ nhà (small/mid/large) mẫu quá ít (37/31/39), không đáng tin: dịch trung vị −1,2/−3,2/−3,7 m cho GBA, không cải thiện kiểm chứng.
- GBA `var` (độ lệch dự đoán) tương quan 0,58 với sai số thật → dùng được làm độ tin cậy nếu dùng GBA (vd bỏ GBA khi var > 4).

## R2.4 Google Open Buildings 2.5D Temporal: truy cập và giấy phép
- **Truy cập được**: ô GeoTIFF 25.000×25.000 px, 0,5 m, EPSG:32648, 3 băng float32 (`building_fractional_count`, `building_height` m, `building_presence`), khối 512×512 (nén), 1.615.113.471 byte. URL: `https://storage.googleapis.com/open-buildings-temporal-data/v1/geotiffs/3135c_2023_06_30/tile_Vr9AytLJtkk.tif`. Tải bằng Range 32 MB/lần qua proxy này ổn (khoảng 20 phút), rồi `rasterio` đọc cửa sổ cục bộ tức thì (cửa sổ bbox game 3×3360×2920 px, 118 MB). Ô này phủ trọn bbox game (UTM x 587.862–589.204, y 2.324.760–2.326.316; ô bắt đầu 580.608 / 2.330.060).
- **Phủ**: 7.074/7.293 nhà (97 %) có độ cao (không cần khớp hình vì là raster). Theo cỡ: nhỏ 97 %, vừa 98 %, lớn 98 %. GBA khớp hình IoU ≥ 0,4 chỉ 1.451 nhà (20 %; nhỏ 14 %, vừa 46 %, lớn 89 %) vì hình GBA/Google gộp cả dãy nhà còn OSM tách từng mảnh.
- **Độ phân giải thật** ~4 m (raster 0,5 m chỉ là nội suy). Trang Google ghi MAE độ cao 1,5 m nhưng **chỉ kiểm ở Bắc Mỹ, châu Âu, Nhật**; ở đây so với số tầng OSM ra 5,1 m (đã gồm nhiễu thẻ OSM).
- **Giấy phép: CC BY 4.0 HOẶC ODbL 1.0 (tuỳ chọn)** — đã đọc trang chính, không phải `verify` nữa → **không bị ràng buộc phi thương mại**, an toàn hơn GBA cho tương lai. Trích dẫn đề nghị: Sirko et al. 2023, "High-Resolution Building and Road Detection from Sentinel-2", arXiv:2310.11622; trang ghi thêm Copernicus Sentinel (ESA). https://sites.research.google/gr/open-buildings/temporal/
- GBA LoD1: **CC BY-NC 4.0** (đã đọc README HF; trích dẫn Zhu et al. 2025, ESSD 17, 6647, DOI 10.5194/essd-17-6647-2025). https://huggingface.co/datasets/vitrobot/GBA.LoD1 — không có số RMSE trên trang đó. Dùng được theo D30 nhưng không cần nếu có Google.
- Giới hạn vùng: 2.5D Temporal phủ châu Phi, Nam/Đông Nam Á, Mỹ Latinh (Việt Nam có). **Không phủ Nhật/châu Âu/Mỹ** (vd Kyoto) → vùng ngoài phải dùng GBA (toàn cầu, NC) hoặc đoán. Mỗi vùng: tìm ô trong manifest (3,7 MB/múi UTM/năm) + tải 1,6 GB/ô (≈ 12,5 × 12,5 km), hoặc đọc cửa sổ theo Range nếu viết đọc theo khối 512×512 đúng (round 1 treo vì rasterio file-like không gom Range; chưa thử lại).

## R2.5 Quy tắc combo đề nghị và độ phủ
`OSM (height/levels) → Google hiệu chỉnh (nếu presence ≥ 0,3) → GBA hiệu chỉnh (IoU ≥ 0,4, vùng ngoài Google) → đoán theo seed`.
- **Toàn bbox (7.293 nhà)**: OSM 157 (2,2 %); Google+GBA 1.257; GBA riêng 47; Google riêng 5.680; **còn đoán 152 (2,1 %)** → 97,9 % nhà có chiều cao theo dữ liệu (so với 2,2 % hiện nay). Cỡ nhỏ còn đoán 146/6.166.
- **Đoạn Đinh Tiên Hoàng (37 nhà)**: OSM 3, Google+GBA 23, Google riêng 11, đoán 0 (100 %). Tập A (10 nhà mặt phố): OSM 2, Google+GBA 7, Google 1; trung bình đổi 3,0 m so với hiện tại. Tập A+B: GBA khớp 26/37, Google 37/37.
- Tác động toàn khu: cao trung bình 12,7 → 11,9 m; **69 % nhà đổi ≥ 1 tầng, 28 % đổi ≥ 2 tầng** so với đoán hiện tại (nhà phố ống mỏng cao 2–4 tầng nhiều hơn, vài khối lớn bị hạ hoặc nâng).
- Ảnh so sánh: `out/v2_compare.png` (matplotlib 3D, 2 cụm: Tràng Tiền–Bưu điện và Hàng Dầu–Lò Sũ; trái hiện tại, phải theo dữ liệu; không dùng Blender/GPU). Bảng 10 nhà mặt phố tập A (OSM id, OSM, hiện tại, GBA, Google, combo): `out/v2_houses10.md`/`.csv`. Em hiểu "10 nhà mặt hồ" là 10 nhà tập A của round 1 (mặt phố Đinh Tiên Hoàng, phía hồ chứ không phải 175 nhà mặt hồ của kit); chỉ 2/10 có số OSM (Trung tâm Triển lãm 17 m; 910882952 17,1 m) nên truth gần như không có để so riêng.

## R2.6 POI → loại mặt tiền (D25)
Ánh xạ nhóm ngành rộng → `glass` (cửa kính: quần áo, trang sức, điện thoại, làm đẹp/spa, nhà thuốc, văn phòng du lịch, quà, sách…), `shutter` (cửa cuốn: tạp hoá/mini-mart, xe máy, phần cứng, giặt là, thợ), `eatery` (quán mở: nhà hàng, cà phê, bar, ăn nhanh, bánh), `office` (ngân hàng, cơ quan, văn phòng, dịch vụ chuyên nghiệp), `hotel` (khách sạn, hostel, nhà nghỉ), `civic` (trường, đền chùa, bệnh viện, nhà hát, bảo tàng: không phải mặt tiền cửa hàng), `none`. Mã: `s19_poi_facade.py` (bảng ánh xạ OSM `shop/amenity/tourism/office/craft` và Overture `basic_category` nằm đầu file). Nguồn: OSM 2.506 POI (2.125 có nhóm), Overture 14.646, trong đó conf ≥ 0,8 là 2.905 (2.543 có nhóm). Gán POI vào nhà khi POI nằm trong hoặc ≤ 5 m hình nhà.
| Phạm vi | nhà | có ≥ 1 nhóm | % | ghi chú |
|---|---|---|---|---|
| Đoạn, tập A (mặt phố) | 10 | 10 | 100 % | civic 1, office 3, eatery 3, glass 3; 4 nhà cả 2 nguồn đồng ý nhóm |
| Đoạn, A+B | 37 | 18 | 49 % | glass 7, office 4, eatery 4, hotel 2, civic 1 |
| Cả bbox | 7.293 | 3.469 | 48 % | eatery 1.451, hotel 878, glass 731, office 179, shutter 133, civic 97; 1.057 nhà cả 2 nguồn có POI |
| Cả bbox, nhà 25–300 m² (nhà phố) | 4.679 | 2.542 | 54 % | eatery 1.097, hotel 677, glass 527, shutter 106, office 88, civic 47 |
- 1.549/3.469 nhà (45 %) có POI thuộc nhiều nhóm khác nhau (tầng trệt một nhóm, tầng trên khách sạn/văn phòng) → cần luật ưu tiên: tầng trệt = `eatery`/`glass`/`shutter` hơn `hotel`/`office` (hotel ở tầng trên: vẽ cửa sảnh nhỏ); chưa có số liệu kiểm tay.
- `shutter` bị thiếu thật (133): cửa hàng tạp hoá/sỉ ít được gắn thẻ, nên "không có POI" ≠ "không có cửa hàng"; mặc định nhà không có dữ liệu = `shutter` hoặc điển hình (giữ D23).
- Hàm ý D25: **dùng được mà không phạm D25** vì chỉ chọn biến thể cửa (kính/cuốn/mở/sảnh) từ nhóm ngành rộng, không vẽ tên, không lộ nghề cụ thể (không có "tiệm vàng", chỉ có "mặt kính"); không có chữ đọc được. Chưa tăng độ chính xác "từng căn": Overture 85 % POI conf < 0,8, trạng thái hoạt động gần như trống. Giữ nguyên chữ "minh hoạ, không đúng từng căn" ở mục Nguồn dữ liệu.

## R2.7 Geocoder cho D29 (`out/v2_geocode.txt`, `out/v2_geocode2.txt`)
18 truy vấn (tên có/không dấu, biệt danh, gõ sai, tiếng Anh/Nhật/Tây Ban Nha). Tôn trọng chính sách Nominatim (≤ 1 req/s, User-Agent riêng, cache; https://operations.osmfoundation.org/policies/nominatim/ — cấm gõ-đến-đâu-gợi-ý-đến-đó, chỉ gọi khi bấm Enter).
- **Nominatim thuần: đúng ở top-1 11/18**, không chịu lỗi chính tả: "hoan kiem lak", "kyoto fushimi inri", "sagrada familia barcelon", "eifel towr", "shibuya crosing tokyo", "nha tho lon ha noi" → rỗng. "ho guom" → ra 3 nhà hàng "Ho Guom" ở Ottawa/München/Überlingen (sai). Có dấu/không dấu (ho hoan kiem, pho co hoi an, van mieu quoc tu giam, chua mot cot, dinh tien hoang ha noi) đều ra đúng. "hang chau tay ho" → Tây Hồ, Hàng Châu (Trung Quốc): vẫn là một cách hiểu hợp lệ (câu mơ hồ).
- **Wikipedia opensearch (en.wikipedia.org/w/api.php, srinfo=suggestion, 1 req/s)**: cho "DID-YOU-MEAN" cho lỗi chính tả (kyoto fushimi inari, sagrada familia barcelona, eiffel tower, shibuya crossing tokyo) và tên bài đúng cho biệt danh ("ho guom" → Hoàn Kiếm Lake; "nha tho lon ha noi" → St. Joseph's Cathedral, Hanoi).
- **Quy trình 2 bước thử được**: (1) Nominatim; (2) nếu rỗng/nghi ngờ: gợi ý Wikipedia (suggestion hoặc tiêu đề top-1) → Nominatim lại; (3) nếu vẫn rỗng: bỏ dần từ cuối. Kết quả: cả 7 ca Nominatim thất bại + "ho guom" đều ra đúng ở top-1 (hoan kiem lak chỉ ra "Phường Hoàn Kiếm" nhờ bỏ từ cuối, gần đúng; các ca còn lại ra đúng địa điểm), **18/18 có đáp án đúng trong danh sách để người chọn**.
- **Photon (photon.komoot.io): 503 Service Unavailable mọi truy vấn** (thử 2 lần, 17+5 yêu cầu) → không dùng được từ máy này; không phụ thuộc vào nó. Nếu cần tự chịu lỗi chính tả thật: dùng Photon tự dựng hoặc Wikipedia suggestion như trên.
- Hàm ý D29: cho người chọn trong ≤ 5 kết quả (đúng như D29 viết), hiện tên chuẩn + tỉnh/quốc gia + toạ độ; cache theo chuỗi truy vấn; mỗi lần dựng vùng chỉ cần 1–4 yêu cầu.

## R2.8 Khuyến nghị theo mục (go / no-go)
| Mục | Quyết định | Lý do |
|---|---|---|
| Chiều cao: Google 2.5D hiệu chỉnh làm nguồn chính | **GO** | phủ 97 %, MAE 5,1 m (1,5 tầng) so với đoán 10 m (3 tầng), CC BY/ODbL, không ràng buộc NC |
| GBA | **Chỉ dự phòng** (vùng ngoài Google, ví dụ Nhật/châu Âu) | kém Google 1,3 m, chỉ khớp 20 % hình, CC BY-NC |
| Overture Buildings / Microsoft | **NO-GO** | như round 1 |
| OSM height/levels | giữ nguyên ưu tiên số 1 | |
| Nhà lớn (> 600 m²) | **Giữ cẩn thận**: dùng nhưng kẹp, hoặc để landmark/kit xử lý | MAE 6,9 m, ±1 tầng chỉ 48 % |
| POI → nhóm mặt tiền | **GO có điều kiện** | phủ 54 % nhà phố; cần thêm biến thể cửa (kính/cuốn/quán mở/sảnh) trong kit; không phạm D25 |
| Tên cửa hàng vẽ lên | **NO-GO** | D25 |
| Geocoder D29 | **GO** với quy trình Nominatim + Wikipedia suggestion + cho chọn; bỏ Photon công cộng | |
| Ảnh đường phố (Mapillary) | chờ token | như round 1 |

### Kế hoạch gắn vào pipeline (không đụng gì trong vòng này)
1. **Script sidecar mới** `pipeline/heights_sidecar.py` (cùng kiểu `fetch_chunked.py`): (a) chọn ô Google từ manifest theo bbox vùng, tải Range vào `data/raw/heights/google/`; (b) đọc cửa sổ bằng rasterio (port từ `experiments/realdata/s20_google_read.py`: trung vị `building_height` với `presence ≥ 0,5` trong hình nhà); (c) hiệu chỉnh `h = 1,81 + 0,80 g`, kẹp [7,2; 120]; (d) ghi `data/raw/heights/<vùng>.json` = `{osm_id: {"h": m, "src": "google"}}` chỉ cho nhà KHÔNG có thẻ OSM; ngoài vùng Google dùng bản GBA (`s14`/`s15` đã có đọc parquet source.coop). Lúc dựng game không cần mạng.
2. **`pipeline/zone.py::levels_of`**: giữ hai nhánh `height` và `building:levels` (ưu tiên 1, 2); chèn **trước nhánh đoán theo seed**: nếu `b["id"]` có trong sidecar (nạp một lần qua `configure(rc)` từ `regions/<id>.json` khoá mới `heightsSidecar`) → `h = sidecar h; return max(1, round((h-0.6)/FLOOR_H)), h, "google"`. Nhánh đoán giữ cho nhà không có dữ liệu (2 %). `prepare()` (gộp chiều cao `building:part` vào nhà mẹ) giữ nguyên, chỉ chạy khi không có thẻ.
3. Mục "Nguồn dữ liệu": thêm Google Open Buildings 2.5D Temporal (CC BY 4.0, Sirko et al. 2023); thêm TUM GlobalBuildingAtlas chỉ khi dùng GBA. Thêm dòng "chiều cao nhà là ước lượng từ vệ tinh, sai trung bình ~1,5 tầng".
4. Dựng lại city/tile, xem ảnh vài phố (Hàng Bông? Đinh Tiên Hoàng) so với ảnh tham chiếu; cập nhật `pipeline/_docs/zone.py.md`, SPEC (D4/D29), HANDOFF.
5. D29 (vùng mới): cùng script sidecar chạy theo bbox; vùng ngoài Google dùng GBA, vùng không có cả hai dùng đoán và báo "minh hoạ".
Công sức: script sidecar + hiệu chỉnh + kiểm 0,5–1 ngày; nối zone.levels_of + config + dựng lại + review ảnh 0,5 ngày; POI → nhóm mặt tiền (kit cần thêm biến thể cửa) 1–2 ngày (không đổi so với vòng 1); geocoder D29 0,5 ngày. Muốn tăng độ tin cậy nhà lớn/nhà ống nhỏ: nhập tay thêm 30–50 nhà ở phố ống (đếm tầng từ ảnh Wikimedia/Mapillary) để hiệu chỉnh theo cỡ — 0,5 ngày.

### Chặn / việc mở (vòng 2)
- Bộ chuẩn nhỏ (157) và lệch về nhà lớn/nổi bật; chưa biết sai số thật cho mảnh nhà ống < 40 m² (4.500 nhà). Cần ≥ 30 nhà ống đã đếm tầng thủ công.
- Google chỉ phủ Nam/Đông Nam Á, châu Phi, Mỹ Latinh; Nhật/châu Âu cần GBA (NC).
- Đọc cửa sổ Google bằng Range (khỏi tải 1,6 GB/ô) chưa thử lại; cần cho D29 nhiều vùng.
- Photon công khai không dùng được (503).

## Vòng 3 — hiệu chỉnh nhà ống (2026-12-23, agent D)
Mục tiêu: 30–50 nhà ống 20–80 m² có số tầng tin cậy (conf ≥ medium) để kiểm Google/GBA cho nhà nhỏ, không đi chụp. **Không đạt**: chỉ 3 nhà medium; còn lại 398 nhà là ước lượng tự động (conf low) chỉ dùng cho thống kê theo cỡ.

**Ảnh vệ tinh** (`s30_esri_meta.py`, `s31_esri_tiles.py`): Esri World Imagery tại bbox = Vantor (Maxar) Legion **LG04, ngày 2025-06-01**, 0,34 m, sai vị trí khai báo 8,47 m, cấp tối đa z19 (z20 không có). Giờ chụp không có trong metadata; bóng đổ về hướng tây (~265°), tỉ lệ bóng/cao đo được ≈ 0,8 → mặt trời ~50° (≈ 9 h sáng ngày 1/6, `sunpos.py`). Ảnh chụp xiên: nhà cao bị lệch mái hàng chục m so với chân (thấy mặt tường), nên nhà > ~30 m không đo được bằng bóng. 572 ô z19 + ảnh ghép `cache/esri_z19_mosaic.png` (git-ignored).

**Cách 1 — bóng nắng** (`s34_shadow.py` đo, `s36_shadow_cal.py`/`s37_shadow_small.py` hiệu chỉnh + ảnh QC, `s38_small_bias.py`): tia từ cạnh nhà hướng về phía bóng, bỏ tia chạm hình nhà OSM khác trong 8 m, độ dài đoạn tối (loại tán cây theo màu xanh). 1.496 nhà có số đo, 983 đạt chuẩn chất lượng.
- Trên bộ chuẩn OSM trong vùng hợp lệ (cao 6–30 m, bóng ≥ 3 m, n = 25): `h = 7,04 + 0,79 L`, LOO **MAE 3,8 m / 1,16 tầng, ±1 tầng 64 %** (tỉ lệ thuần h = 1,23 L: 4,0 m, 56 %). Nhà cao hơn: bóng vượt 22 m hoặc bị mái lệch che → hỏng hoàn toàn (BIDV 83 m đo ra L = 1,7 m).
- **Xem bằng mắt** 16 nhà ống tốt nhất (`out/v3_qc_0.png`): chỉ 3/16 rõ ràng (bóng rơi xuống đất trống). Lỗi chính: (a) nhà đích nằm trong bóng của nhà cao bên cạnh phía đông, thuật toán đo nhầm bóng hàng xóm; (b) phía tây là mái nhà chưa có trong OSM (OSM thiếu hình) → "đất trống" giả; (c) tán cây. Tỉ lệ đạt ~20 % → muốn 30–50 nhà medium phải xem tay ~200 ô (không đủ lượt trong vòng này).
**Cách 2 — ảnh Commons** (`s33_commons_geo.py`, `s35_commons_houses.py`): 3.472 ảnh có toạ độ trong bbox; 48 ảnh tên có địa chỉ "<tiệm>, <số> <phố>, Hà Nội" (một tác giả, 2015, CC BY-SA 4.0), 11 là nhà ống (Hàng Da, Hàng Gà, Bát Đàn, Hàng Bông, Quán Sứ, Đường Thành), khớp được hình OSM qua tên POI Overture (Normes, Sacombank, Hanoi City Palace). **Nhưng cả 11 ảnh chụp ngang tầng trệt, mái bị cắt** (`out/v3_commons_sheet.png`) → không đếm được tổng số tầng: **0 mẫu**. Ảnh `data/raw/facade_refs/` không có toạ độ/địa chỉ → không gán được hình.
**Cách 3 — OSM/Wikidata**: chỉ 9 nhà 20–80 m² có `addr:*`, 0 có số tầng ngoài 31 nhà nhỏ đã nằm trong bộ chuẩn 157 → không thêm được gì.

**So sánh theo cỡ (Google hiệu chỉnh trừ chiều cao bóng, trung vị, `out/v3_small_bias.json`)**:
| Cỡ (m²) | n | Google cal − bóng | GBA cal − bóng (n) |
|---|---|---|---|
| 20–40 | 185 | −1,7 m | −4,7 (25) |
| 40–80 | 206 | −1,5 m | −4,8 (40) |
| 80–150 | 152 | −2,1 m | −3,9 (48) |
| 150–600 | 185 | −2,6 m | −3,3 (82) |
| > 600 | 47 | +0,4 m | −1,0 (45) |
Nhà 20–80 m² (n = 388, so với bóng, conf low): Google thô MAE 3,0 m / ±1 tầng 78 %; **Google cal 2,75 m / 81 %**, thiên lệch −1,6 m; Google cal + 1 m: 2,4 m / 84 %; GBA cal 5,2 m / 54 % (thiên thấp −5 m, chỉ 61 nhà khớp). Ba nhà medium: Google cal thấp hơn bóng 3,9 m (n quá nhỏ). Lưu ý: hai phép đo cùng bị co về giữa (hệ số 0,79–0,80) nên MAE giữa chúng **thấp hơn sai số thật**.

**Kết luận / đề xuất**: chênh lệch Google − bóng gần như **giống nhau** cho 20–40, 40–80, 80–150, 150–600 m² (khác nhau ≤ 1 m, nhỏ hơn nhiễu 3,8 m của phép bóng) → **không có bằng chứng cần công thức riêng cho nhà ống**; giữ công thức toàn cục `h = 1,81 + 0,80 g`, kẹp [7,2; 120]. Nếu muốn, có thể thử `h_nhỏ = 1,81 + 0,80 g + δ` với δ ∈ [0; +1,5] m cho nhà < 80 m² (mức trung bình bóng cao hơn Google ~1,6 m, nhưng mức tuyệt đối của bóng phụ thuộc chặn 7,04 và nhà được chọn là nhà cạnh khoảng trống — thường mặt phố rộng, có thể cao hơn trung bình), chưa đủ tin để bật mặc định: **cải thiện không đáng kể so với công thức vòng 2**. GBA nhà nhỏ thiên thấp ~5 m so với bóng → càng nên chỉ dùng GBA làm dự phòng.
**File cho agent A**: `data/raw/heights/calib_hanoi.json` = `{_readme, size_class_offset_m (0 cho mọi cỡ), eval_vs_shadow, rows:[{osm_id, floors, height_m, method, evidence, conf, area_m2}]}`; 401 dòng, 3 medium, 398 low. Không dùng dòng low để ghi đè từng nhà.
**Muốn đạt 30–50 nhà medium**: (1) xem tay thêm ~10 tờ QC (`python s37_shadow_small.py 200`) và chỉ nhận ca bóng rơi xuống mặt đường rộng hướng Bắc–Nam; (2) ảnh đường phố toàn thân nhà (Mapillary cần token; ảnh Commons "Phố X, Hà Nội 00N" chụp cả dãy — cần gán từng căn bằng tay); (3) ảnh vệ tinh lập thể/ngày khác (bóng dài mùa đông) sẽ tốt hơn ảnh tháng 6 bóng ngắn.
