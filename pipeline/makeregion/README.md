# pipeline/makeregion — dựng vùng từ tên (D29)

Một lệnh: gõ tên nơi (sai chính tả vẫn được) → tìm vị trí → lập vùng → tải dữ liệu → dựng tile → kiểm tra → đưa vào game. Chạy lại cùng lệnh thì bỏ qua bước đã xong, làm tiếp sau khi tắt máy giữa chừng.

## Cách dùng

```
python -m pipeline.makeregion "Hồ Gươm" --dry-run                       # -> đã có ha-noi, in kế hoạch các bước cũ, không ghi gì
python -m pipeline.makeregion "Văn Miếu Quốc Tử Giám" --id van-mieu --size-km 0.4 --yes   # vùng mới 2x2 tile, chạy hết
python -m pipeline.makeregion --resolve-json "<tên>"                    # màn hình bắt đầu: danh sách ứng viên (JSON), không ghi
python -m pipeline.makeregion --estimate-json --pick-lat LAT --pick-lon LON --name "<nhãn>" [--size-km X] [--id slug]
python -m pipeline.makeregion --yes --pick-lat LAT --pick-lon LON --name "<nhãn>" [--id slug] [--size-km X] --progress-json <file>
python -m pipeline.makeregion --regions-json                           # trang "Các vùng đã dựng": mọi vùng, đã vào game chưa, phần cũ
python -m pipeline.makeregion --delete-region <id> [--confirm-home]    # dời vùng vào data/work/_trash/<id>-<giờ>/ + ghi lại manifest
```

Tùy chọn: `--pick N` (tên trùng nhiều nơi), `--id`, `--size-km` (ô n×n bám lưới tile quanh điểm, 0,4 km = 2×2), `--new` (không dùng lại vùng có sẵn), `--own-frame` (gốc riêng dù gần vùng khác), `--steps a,b` (chỉ chạy các bước này), `--force a,b` (làm lại), `--no-publish`, `--publish-protected` (cho phép đưa đè ha-noi), `--offline` (chỉ dùng cache geocode), `--lock-wait PHÚT`, `--threads N`.
Mã thoát: 0 xong, 1 lỗi, 2 không thấy nơi nào, 3 trùng tên (cần `--pick`), 4 đã hủy, 5 vùng mới cần `--yes`.

## Các bước

| Bước | Làm gì | Coi là xong khi |
|---|---|---|
| resolve | `regionsetup.resolve()`; so với vùng có sẵn (gốc cách ≤ 500 m hoặc điểm nằm trong bbox vùng) → dùng lại id + config, báo "đã có" | luôn chạy (cache) |
| config | ghi `pipeline/regions/<id>.json` (style theo nước, snapshot OSM "base" = vùng + 100 m, detail zone mặc định, `heightsSidecar`, `frame`, `sharedTiles`) | file đã có (không bao giờ ghi đè) |
| coverage | `regionsetup.coverage.hints` → `data/work/<id>/makeregion/coverage.json` | luôn chạy (cache Overpass) |
| osm | `fetch_osm.py --base` rồi `--tiles missing` | đủ 6 lớp snapshot + không thiếu tile |
| heights | `heights_sidecar.py <id>` (Google 2.5D nếu phủ, GBA dự phòng; lỗi thì thử lại `--no-gba`) | file sidecar mới hơn dữ liệu OSM |
| poi | `hooks poi` (poi_facade trên OSM của đúng vùng) | `data/raw/poi/<id>.json` mới hơn OSM |
| build | khóa `data/work/.blender.lock`, `PYTHONHASHSEED=0 blender -b -t 3 --python build_city.py -- --region <id> --tiles missing --stage data/work/<id>/stage`; tile cũ hơn code/dữ liệu bị xóa marker để dựng lại; sau đó `hooks fixup` | mọi tile có `tile.done` mới hơn GEN_FILES + config + heights + poi + OSM |
| checks | `check_tiles --stage`, `hooks seam`, `check_trees --tiles all-built`, `check_region.py` (ha-noi) / `hooks regioncheck` (vùng khác) | marker `checks` giữ sha của region.json staging |
| publish | `publish.py`: chép vào `data/work/<id>/publish/new`, kiểm bytes+sha256, đổi thư mục (cũ → `publish/prev`) | region.json live = staging |
| manifest | `hooks manifest` (write_manifest + fixup vùng không phải ha-noi) | manifest mới hơn region.json live và có tên vùng |
| summary | thời gian từng bước, dung lượng, nguồn + giấy phép, phần còn thiếu | luôn chạy |

Bước nào cũ thì mọi bước sau cũng cũ ("after <bước>"). Marker: `data/work/<id>/makeregion/<bước>.json` = `{step, fp, at, sec, info}`, ghi tmp + `os.replace` sau khi bước xong. Vùng dựng tay (ha-noi) không có marker vẫn được nhận "xong" nhờ so thời gian file ra/vào. Log: `data/work/<id>/makeregion/run.log` + `<bước>.log`.

## Khung chung (frame)

Nơi mới cách gốc một vùng có sẵn ≤ 30 km thì dùng **chung gốc + lưới tile** của vùng đó (`"frame": "ha-noi"`), id tile là id toàn cục, để bay liền giữa các vùng. Tile đã nằm trong vùng khác cùng frame thì bỏ khỏi `areas` (mỗi tile còn lại một area `tiles`) và ghi vào `sharedTiles`, không dựng lại. Mọi tile đều đã có → coi là "đã có" vùng đó. Nơi xa mọi vùng → gốc riêng (`frame` = id của nó). Ước tính và log báo "nối liền với <tên vùng>".

## Hợp đồng tiến độ (cho màn hình bắt đầu)

- Tìm: `--resolve-json "<tên>"` → `{query, candidates:[{label, lat, lon, country_code, confidence, existing_region_id|null, joins_region_id|null}], ambiguous, confidence}`; không ghi gì ngoài cache geocode (`data/raw/geocode_cache/makeregion_picks.json` giữ ứng viên để lệnh dựng tìm lại đúng nơi).
- Ước tính: `--estimate-json` + tham số chọn → `{regionId, exists, frame, joinsRegion:{id,name}|null, sharedTiles, msg_vi, tiles, tilesToBuild, estMinutes, estMB, downloadMB, sources:{osm, google_heights, gba, overture}, stepSec}`; không ghi.
- Dựng: `--yes --pick-lat --pick-lon --name [--id] [--size-km] --progress-json <P>`. File P được ghi lại nguyên khối (tmp + os.replace) sau mỗi thay đổi và mỗi 5 s:
  `{"state": "running|done|error|cancelled", "step", "stepIndex", "steps": [{"id", "title_vi", "state": "pending|running|done|skipped|error", "sec"}], "pct", "msg_vi", "etaS", "startedAt", "regionId", "error_vi", "logTail": [5 dòng cuối], "waiting": true khi chờ khóa Blender, "tiles": [{"k": "x_y", "s": "wait|download|build|check|done|fail|shared"}], "summary": null | {"sec", "mb", "tiles", "shared", "credits": [...], "missing_vi": [...]}}`.
  Bước dài báo theo ô: "Tải bản đồ 3/6", "Dựng ô 3/12", "Kiểm tra 2/4"; chờ khóa Blender: "Đang chờ máy rảnh".
- Hủy: tạo file `<P>.cancel` → dừng ở điểm an toàn (giết tiến trình con; mọi file ghi kiểu atomic, marker chỉ ghi sau bước xong), nhả khóa, state "cancelled", xóa file cancel. Chạy lại lệnh dựng là làm tiếp.
- Chữ `title_vi` / `msg_vi` / `error_vi`: tiếng Việt thường ngày, ngắn, không viết hoa cả câu, không chấm than, không mã nội bộ; lỗi là một câu nói cần làm gì.

## Giao diện dựng vùng (2026-12-24)

Cả luồng chạy từ màn bắt đầu của game (`web/src/startscreen.js` + `builder.js`, API `setup/regionapi.py`): gõ tên → chọn nơi → chọn cỡ (0,4 / 0,8 / 1,2 km) → xem ước tính → Dựng → màn tiến độ (bước + thời gian, thanh + còn khoảng, bản đồ ô theo trạng thái, dòng trạng thái, "Chi tiết" = log cuối) → tóm tắt → "Vào chơi". Trang "Các vùng đã dựng" (`?manage=1`, nút ở menu): dựng lại phần cũ, xóa (vùng chính hỏi 2 lần).
- API chạy CLI qua `regionapi.py --run-job` (nền, BELOW_NORMAL) để ghi mã thoát vào `<progress>.exit`; UI đổi mã 0–5 thành trạng thái/câu lỗi. `--lock-wait=720`: chờ khóa Blender tới 12 giờ, màn hình hiện "Đang chờ máy rảnh".
- Tiến độ theo ô: `Progress.tiles` do `init_tiles`/`run_osm`/`run_build`/`run_checks` cập nhật; tóm tắt cuối: `summary_doc`.
- Nơi đã có config nhưng chưa vào game (dựng dở) → resolve trả `resume_region_id`, nút "Dựng tiếp" chạy lại cùng lệnh (bỏ qua bước xong).
- Overpass hỏng (502 / mirror lỗi chứng chỉ) → bước poi thử 3 lần (chờ 90 + 180 s) rồi báo "Máy chủ bản đồ đang bận, chờ vài phút rồi bấm Thử lại."

## Thêm một nguồn dữ liệu

1. Viết script tải/tính riêng (ghi atomic vào `data/raw/<nguồn>/<id>.json`), như `heights_sidecar.py`.
2. Trong `steps.py`: thêm `(id, "Tiêu đề")` vào `STEPS` đúng thứ tự, một nhánh trong `status()` (file ra mới hơn file vào), một hàm `run_<id>` gọi `_run(...)`, thêm vào `RUN` và `step_fp`; thêm thời gian ước tính trong `estimate()`.
3. Nếu dữ liệu ảnh hưởng tới tile: thêm file vào `build_inputs()` (và nhờ main thêm vào `_gen_id` của build_city).
4. Ghi công / giấy phép: `regionsetup/coverage.py` (`attribution`) → vào `attribution` của config.

## Hook từ main (D29): đã làm hết ở main, 2026-12-24

1. `tiles.build_region(rid, attribution=None, rc=None)` dùng config vùng (tên, origin, bbox, style, spawns); ha-noi vẫn đúng từng byte. Bỏ `hooks fixup` / `hooks manifest`.
2. `build_city.tile_features`: `landmarks.glb` chỉ chép khi `rc.landmarks.nodes`; vùng không có hồ thì không làm water (không còn water.glb rỗng giả).
3. `poi_facade.build` đọc snapshot của chính vùng (`use_region_osm`). Bỏ `hooks poi`.
4. `seam_check.check_wires` chỉ so với `prep.pkl` khi vùng là ha-noi (và bỏ span ngõ D31 khỏi phép so). Bỏ `hooks seam`.
5. `check_region.py --region <id> [--stage ROOT]` chạy được cho mọi vùng. Bỏ `hooks regioncheck`.
6. `tilebuild.read_owners` tra chủ nhà qua mọi vùng cùng frame (sổ `pipeline/regions/<id>/ledger/`).

Còn lại ở `hooks.py`: chỉ `HOME` + `has_lake` (ghi chú tóm tắt). Chưa làm: web tải cùng lúc các vùng cùng frame; `seam_check.check_ledger` vẫn chỉ xét sổ của một vùng.

## File

| File | Việc |
|---|---|
| `cli.py` | tham số, các chế độ (resolve-json, estimate-json, dry-run, dựng), hỏi xác nhận, mã thoát |
| `steps.py` | danh sách bước, `status`/`plan`/`estimate`/`execute`, hàm chạy từng bước |
| `regioncfg.py` | so vùng có sẵn, frame, style, config vùng mới |
| `core.py` | marker, dấu vân tay, file tiến độ, hủy, chạy tiến trình con, khóa Blender |
| `publish.py` | P4 tối thiểu: chép + kiểm + đổi thư mục |
| `manage.py` | `--regions-json` (danh sách vùng + phần cũ), `--delete-region` (dời vào `_trash`, không xóa hẳn) |
| `hooks.py` | `HOME`, `has_lake` (hết lách tạm) |
| `tests/test_makeregion.py` | test offline: tên → ha-noi, frame, marker, tiến độ/hủy, kế hoạch, publish |

## Liên kết

- [../regionsetup/README.md](../regionsetup/README.md) (tìm tên, đề xuất), [../README.md](../README.md) mục "Dựng vùng từ tên (D29)", `docs/SPEC.md` D18/D29/D30, `docs/D18_PLAN.md` (P4).
- Màn hình bắt đầu: `web/src/startscreen.js` + `builder.js`, `setup/regionapi.py` (dùng chung bởi `web/serve.mjs`, `setup/play.py`) gọi các lệnh trên — qua: hợp đồng tiến độ ở trên.
