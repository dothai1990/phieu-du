# heights_sidecar.py

Cập nhật: 2026-12-23

**Mục đích**: Chiều cao nhà theo dữ liệu vệ tinh (SPEC D4 + D30). Ghi `data/raw/heights/<vùng>.json` = `{osm_id: {"h": m, "src": "google"|"gba", "conf": 0..1}}` (+ khóa `_meta`) cho các nhà **không** có thẻ OSM `height`/`building:levels`. `zone.levels_of` đọc file này (qua `configure(rc)`, khóa vùng `heightsSidecar`); lúc dựng không cần mạng.

## Bản đồ
- Hằng: `CAL_G = (1.81, 0.80)` (Google), `CAL_B = (0.56, 0.76)` (GBA) — công thức vòng 2 (`experiments/realdata/out/v2_eval.json` `coefs_full`, 157 nhà OSM có thẻ); `PX_PRES 0.5`, `MEAN_PRES 0.3`, `GBA_IOU 0.4`; kẹp `[3.9 m (1 tầng), 120 m]`; `EPOCH "2023_06_30"`.
- `region_buildings(rc)`: nhà (không phải `building:part`) của các tile trong `areas` của vùng, nạp bằng `osmdata.load_buildings` (id giống hệt zone: relation = id×10+k); ring lat/lon tính ngược từ `geo.east_north` (tuyến tính nên đúng cho mọi vùng).
- `google_tiles(bbox, epsg)`: liệt kê manifest `v1/manifests/*_EPSG_<epsg>_2023_06_30.json` (GCS JSON API, `matchGlob`), tải manifest (vài MB, cache `data/raw/heights/google/manifests/`), trả ô GeoTIFF giao bbox kèm phạm vi UTM.
- `tile_cached`/`ensure_tile`: ô đã xong (`.done`) → dùng; có trong `experiments/realdata/cache/gt_tile/` → hard link (không tốn chỗ); không thì chạy `pipeline/fetch_chunked.py` (Range 32 MB, tiếp tục được, BELOW_NORMAL).
- `google_raw`: rasterio đọc băng 2 (`building_height`) + 3 (`building_presence`) theo cửa sổ khối ~1 km; mỗi nhà: trung vị chiều cao các pixel trong hình có presence ≥ 0,5 (không có thì h > 0), presence trung bình, số pixel.
- `gba_rows`/`gba_raw`: GBA LoD1 (parquet source.coop qua pyarrow S3 ẩn danh; tên ô 5° `e105_n25_e110_n20`, cách viết W/S là `verify`); cache `data/raw/heights/gba/<vùng>.json`; khớp hình OSM–GBA IoU ≥ 0,4 (IoU bất biến với phép chiếu tuyến tính).
- `load_calib`/`class_offsets`: hiệu chỉnh theo cỡ nhà (small < 150 m², mid < 600, large) từ `data/raw/heights/calib_*.json` (agent D). Dạng nhận: `{"buildings"|"houses"|"items"|"rows": [{"osm_id"|"id", "h"|"height"|"height_m"|"truth_h" | "levels"|"floors"}]}` hoặc list; hoặc `{"classes": {"small": {"offset": m}}}` (ưu tiên). Lệch = trung vị (thật − Google hiệu chỉnh) khi ≥ 8 nhà/lớp, kẹp ±6 m. Chưa có file → không lệch. Dòng `conf: "low"` bị bỏ qua (đo bóng của agent D sai ~3,8 m, quá nhiễu); `calib_hanoi.json` hiện còn 3 dòng medium < 8 → không lệch (2026-12-23).
- `estimate`: Google (nếu presence TB ≥ 0,3) → GBA → `None` (zone đoán). `conf` Google = presence × min(1, pixel/16); GBA = 1/(1+var/4).
- `build(rid)`: ô có sẵn trước; ô còn phải tải (~1–1,6 GB) chỉ tải khi phục vụ ≥ 2 % số nhà còn trống (`--all-tiles` để ép). Ghi sidecar + `data/work/heights/<vùng>.tagged.json` (ước lượng cho nhà CÓ thẻ OSM, chỉ để `--check`). Ghi nguyên tử, sắp theo id → chạy lại ra file giống hệt byte (đã kiểm md5).
- `check(rid)`: dry-run không Blender: tỉ lệ nguồn, phân bố tầng trước/sau, % nhà đổi tầng, kiểm bất thường, MAE bộ giữ riêng 42 nhà của vòng 2 (lấy id từ `experiments/realdata/out/v2_table.json`, không có thì băm id < 30). Chỉ dùng cho ha-noi (osmdata nạp ảnh chụp nền).

## Lệnh
```
python pipeline/heights_sidecar.py ha-noi            # dựng/làm mới sidecar (~2 phút khi ô đã có)
python pipeline/heights_sidecar.py ha-noi --check    # báo cáo dry-run
python pipeline/heights_sidecar.py ha-noi --no-gba   # chỉ Google
```

## Kết quả ha-noi (2026-12-23)
7.424 nhà; sidecar 7.106 mục (google 7.059, gba 47), 164 có thẻ OSM, 154 không dữ liệu (đoán). Ô dùng: `tile_Vr9AytLJtkk.tif` (bỏ qua 2 ô S2 chồng lấn chỉ thêm 4 + 18 nhà). Dry-run: xem `zone.py.md`.

## Liên quan
zone.py (đọc sidecar), fetch_chunked.py (tải ô), osmdata.py, region.py, geo.py, write_manifest.py (`height_credits` đọc `_meta.counts`), setup/make_data_manifest.py (`heights/google/`, `heights/gba/` LOCAL-ONLY). Nghiên cứu: docs/research/realdata_feasibility.md (Vòng 2, R2.3–R2.8); mã gốc experiments/realdata/s20_google_read.py, s21_eval_all.py, s14/s15.

## Được dùng bởi
Chạy tay trước khi dựng (docs/BUILD.md mục 2b). `zone.configure(rc)` đọc đầu ra.

## Giấy phép
Google Open Buildings 2.5D Temporal: CC BY 4.0 (hoặc ODbL), Sirko et al. 2023 arXiv:2310.11622. GBA LoD1: CC BY-NC 4.0 (TUM, Zhu et al. 2025) — dùng được vì game phi thương mại (D30).
