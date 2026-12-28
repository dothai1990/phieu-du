# pipeline/regionsetup/ — D29: tên địa điểm → vùng đề xuất

Cập nhật: 2026-12-23

Anh gõ tên nơi đến (sai chính tả, không dấu, biệt danh, tiếng Anh) → danh sách ứng viên đã xếp hạng (cờ "mơ hồ" khi 2 nơi xa nhau điểm gần bằng) → đề xuất vùng theo đúng schema `pipeline/regions/<id>.json` (D18) + số tile + gợi ý vùng phủ dữ liệu + ghi công. Công cụ pipeline, chưa có giao diện (tên hiển thị đã sạch cho màn chọn sau này). KHÔNG ghi vào `pipeline/regions/` — người chọn rồi chép.

## Chạy
```
python -m pipeline.regionsetup "ho guom"                     # ứng viên + đề xuất cho #1 (chữ)
python -m pipeline.regionsetup "tay ho" --pick 4 --json      # đề xuất cho ứng viên 4, in JSON đầy đủ
  --country vn  --limit 5  --offline (chỉ cache)  --no-coverage (bỏ Overpass)  --out data/work/regionsetup/<id>.json
python -m unittest pipeline.regionsetup.tests.test_resolver   # kiểm offline từ cassette (tất định)
python -m pipeline.regionsetup.tests.test_resolver --record    # online: ghi thêm cassette thiếu + in bảng
```
Mã thoát: 0 ổn · 2 không tìm thấy · 3 mơ hồ mà chưa `--pick` (vẫn in đề xuất cho #1). Chạy từ gốc repo (Python 3.10+, chỉ thư viện chuẩn).

## Index file
| File | Vai trò |
|---|---|
| `geocode.py` | chuẩn hoá (bỏ dấu, viết tắt, biệt danh, sửa chính tả từ chung, tên Hán-Việt → Anh), Nominatim → Wikipedia gợi ý → bỏ dần từ cuối, gộp + xếp hạng, cờ mơ hồ ([_docs/geocode.py.md](_docs/geocode.py.md)) |
| `coverage.py` | gợi ý phủ dữ liệu: 1 truy vấn Overpass `out count` + bảng tĩnh (Google 2.5D theo nước, GBA toàn cầu, Mapillary cần token, cờ Trung Quốc GCJ-02…) ([_docs/coverage.py.md](_docs/coverage.py.md)) |
| `propose.py` | ứng viên → config vùng D18 (kiểm bằng `region.RegionConfig`), khung theo loại nơi, số tile ([_docs/propose.py.md](_docs/propose.py.md)) |
| `net.py` | HTTP (TLS kiểm chứng) + cassette `data/raw/geocode_cache/<nguồn>.json` + giãn cách theo host ([_docs/net.py.md](_docs/net.py.md)) |
| `cli.py`, `__main__.py` | dòng lệnh `python -m pipeline.regionsetup` ([_docs/cli.py.md](_docs/cli.py.md)) |
| `tests/` | 30 truy vấn (18 vòng 2 + 12 mới), tỉ lệ top-1/top-5, mơ hồ "tây hồ", schema đề xuất ([tests/README.md](tests/README.md)) |

## Liên kết
- `../makeregion/` — luồng dựng vùng một lệnh dùng `resolve()` + `propose()` của thư mục này ([../makeregion/README.md](../makeregion/README.md)).
- Luồng: `cli` → `geocode.resolve` (→ `net.fetch_json` nguồn `nominatim`/`wikipedia`) → `propose.propose` (→ `coverage.hints` → `net` nguồn `overpass`; → `pipeline/region.py` `RegionConfig` + `tiles_of_bbox`, `pipeline/geo.py` `Region`, `pipeline/tiles.py` hằng lưới).
- Cache/cassette: `data/raw/geocode_cache/{nominatim,wikipedia,overpass}.json` (JSON thường, commit git, ~70 KB; chỉ lưu trường cần dùng; lỗi không lưu để lần sau thử lại).
- Nguồn đã kiểm khả thi: `docs/research/realdata_feasibility.md` (R2.7 geocoder, R2.x chiều cao/POI); quyết định: `docs/SPEC.md` D18, D29, D30; schema vùng: `docs/D18_PLAN.md` 2.1, `pipeline/regions/ha-noi.json`.
- Thí nghiệm gốc: `experiments/realdata/s17_geocode.py`, `s17b_geocode2.py` (không dùng lại code, chỉ ý tưởng).

## Chính sách mạng
Nominatim ≤ 1 yêu cầu/giây (giãn 1,1 s), User-Agent riêng không có thông tin cá nhân, lưu mọi phản hồi, chỉ gọi khi bấm (không gợi ý theo phím gõ), không chạy hàng loạt; Wikipedia giãn 0,5 s; Overpass 3 s, xoay 3 mirror. Một lần dựng vùng mới: 1–6 yêu cầu Nominatim + 0–2 Wikipedia + 1 Overpass.
