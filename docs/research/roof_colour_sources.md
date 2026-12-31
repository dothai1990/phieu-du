# Nguồn ảnh cho màu mái thật (kiểm ngày 2026-12-31)

Câu hỏi: có được suy ra giá trị màu / loại mái từng nhà từ ảnh trên không rồi đưa vào game web miễn phí, repo công khai? Tôi không phải luật sư: đây là đọc điều khoản.
Bản chữ các trang đã tải: `data/work/t1231_roofcol/licence/` (git-ignore; `fetch_terms.py` tải lại). Cấm dùng: Google Maps / Street View / Google satellite.

| Nguồn | Độ phân giải, phủ Hồ Gươm | Kết luận cho việc ship |
|---|---|---|
| OpenAerialMap (cảnh "51 thd") | 2,5 cm, ~270 × 270 m, 2025-09-03; chỉ **4 nhà** của vùng `ha-noi` | **ĐƯỢC** (CC BY 4.0, ghi công) |
| Sentinel-2 (Copernicus) | 10 m, toàn vùng | **ĐƯỢC** (ghi "Contains modified Copernicus Sentinel data [năm]"); không đủ cho từng nhà |
| Esri World Imagery | 0,34 m, 100 % 7.424 nhà | **KHÔNG** (trừ khi Esri cho phép bằng văn bản) |
| Bing / Microsoft aerial | chưa tải | **KHÔNG** (cấm trích đặc trưng từ ảnh) |
| Azure Maps imagery | chưa tải | `verify` — chưa đọc được điều khoản; coi như không |

## Esri World Imagery
- Mục item: <https://www.arcgis.com/sharing/rest/content/items/10df2279f9684e4a9f6a7f08febac2a9?f=json> — "licensed under the Esri Master License Agreement"; lớp dùng được trong các app ArcGIS để "data collection and editing".
- Tóm tắt điều khoản (2025-04-21): <https://www.esri.com/content/dam/arcgisonline/docs/tou_summary.pdf> — dùng với phần mềm Esri / thuê bao ArcGIS Online; YOU MAY NOT "Systematically harvest base map tiles…", "Redistribute base map tiles", "Download, redistribute or self-host any content hosted by Esri".
- Master Agreement: <https://www.esri.com/content/dam/esrisites/en-us/media/legal/ma-translations/english.pdf> mục 3.2a (Data chỉ dùng với Product được cấp kèm), 3.2c ("may not otherwise scrape, download, or store Data"), 3.3b (không dùng Data để biên soạn / bổ sung thông tin được công bố cho bên thứ ba).
- Ngoại lệ cho OpenStreetMap (<https://wiki.openstreetmap.org/wiki/Esri>) chỉ áp cho việc vẽ OSM, không áp cho game.
- Hệ quả: 572 ô z19 trong `experiments/realdata/cache/` (tải 2026-12-23 cho nghiên cứu chiều cao) cũng là tải ngoài Esri Content Package. Chỉ giữ cục bộ, không commit; bản sidecar suy từ Esri cũng chỉ cục bộ (`data/work/`, `_meta.ship = false`).

## Bing / Microsoft
- <https://www.bingmapsportal.com/terms> (Last Updated 2024-04-01), mục "No Derivative Works": cấm "tracing or extracting features from Microsoft's maps, including imagery, to create a new work". Bing Maps for Enterprise đang ngừng.
- Azure Maps: <https://www.microsoft.com/licensing/terms/productoffering/MicrosoftAzureMaps> trang rỗng khi tải máy (`verify`).

## Sentinel-2
- <https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice>: cho phép sao chép, phân phối, truyền đạt, "adaptation, modification and combination"; bản đã biến đổi ghi "Contains modified Copernicus Sentinel data [Year]".
- Dùng làm "gam màu theo khu": 10 m = 1 điểm trộn 2–3 nhà ống + ngõ + bóng, nên không gán được cho nhà. Chỉ có thể ước lượng tỉ lệ đỏ / không đỏ theo ô 100–200 m. CHƯA tải thử (`verify`).

## OpenAerialMap
- Danh mục: <https://api.openaerialmap.org/meta?bbox=105.75,20.95,105.95,21.10> → 1 cảnh duy nhất quanh trung tâm: "51 thd", nhà cung cấp `house3d`, UAV, GSD 2,48 cm, bbox 105,850231–105,852668 / 21,019351–21,021796, license "CC-BY 4.0".
- <https://openaerialmap.org/about/>: "All imagery contained in OIN is licensed CC-BY 4.0, with attribution as contributors of Open Imagery Network".
- Dùng hiện tại: ảnh đối chứng để chấm độ đúng của phân loại, và đăng ký vị trí. Muốn ship theo từng nhà trên cả vùng theo đường hợp lệ: cần thêm cảnh bay (tự bay / xin người đóng góp đưa lên OAM, có giấy phép bay).

## Đề xuất
1. Không ship giá trị suy từ Esri.
2. Đường hợp lệ còn lại: (a) xin Esri cho phép bằng văn bản; (b) ảnh flycam CC BY (OAM); (c) người xem ảnh CC BY / Sentinel rồi chỉnh trọng số bảng màu theo khu (không trích giá trị từng nhà).
