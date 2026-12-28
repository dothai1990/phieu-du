# steps.py

Cập nhật: 2026-12-23

**Mục đích**: các bước của luồng D29, mỗi bước có `status` (rẻ, offline) và hàm chạy.

**Bản đồ**: `STEPS` (id, title_vi), `ALWAYS`, `Ctx`, đầu vào: `osm_files`, `gen_files` (đọc tuple `GEN_FILES` trong build_city.py bằng regex + literal_eval, không import bpy), `build_inputs`, `tile_state` (fresh/old/missing theo mtime `tile.done`), `status`, `plan(ctx, force)` (lan "after <bước>"), `estimate` (phút, MB, tải về, frame, `joinsRegion`, `msg_vi` "Nối liền với …"), `run_config/coverage/osm/heights/poi/build/checks/publish/manifest/summary`, `step_fp`, `execute`.

**Logic / vì sao**:
- Marker khớp fp hoặc file ra mới hơn file vào → xong; nhờ vậy ha-noi (dựng tay, không marker) vẫn ra đúng: osm/heights/poi xong, build cũ.
- build: tile có `tile.done` cũ hơn code/dữ liệu → xóa mọi `*.done` của tile đó rồi chạy `--tiles missing` (tile dở dang vẫn dựng tiếp từ bước đã xong; không dùng `--force` vì nó xóa cả tiến độ dở). Đếm dòng "tile X DONE in Ns" để báo "Dựng ô k/n" + ETA.
- checks: fixup trước, rồi 4 lệnh kiểm; marker `checks` lưu sha16 của region.json staging → publish chỉ chạy khi đúng bản đã kiểm.
- Thời gian ước tính mỗi tile = trung bình `secPerTile` các lần chạy trước (mặc định 150 s).

## Liên quan
`hooks.py`, `publish.py`, `core.py`, `pipeline/build_city.py` (tile_main, GEN_FILES), `pipeline/tilebuild.py` (marker `.done`), `pipeline/fetch_osm.py`, `pipeline/heights_sidecar.py`, `pipeline/check_tiles.py`, `pipeline/check_trees.py`, `pipeline/check_region.py`.


## D31/D29 hook (2026-12-24)
Hết gọi `hooks` bằng subprocess: poi/seam/regioncheck/manifest chạy thẳng script chính; bỏ bước `fixup` và water giả; ghi chú 'không có hồ' dùng `hooks.has_lake`.

## Giao diện dựng vùng (2026-12-24)
- `shared_keys(rc)`, `init_tiles(ctx)` (đầu `execute`): ô xong = done, ô cần dựng = wait, ô của vùng khác cùng frame = shared.
- `run_osm`: ô đang tải = download, xong gọi lại `init_tiles`; thiếu = fail. `run_build`: ô đang dựng = build (theo thứ tự, dòng "tile X DONE" → done), lỗi → các ô còn lại = fail. `run_checks`: mọi ô = check, xong trả về done.
- `run_poi`: lỗi Overpass → "Máy chủ bản đồ đang bận, chờ vài phút rồi bấm Thử lại."; lúc chờ thử lại msg "Máy chủ bản đồ đang bận, đang thử lại".
- `summary_doc(ctx, missing)` → `Progress.summary = {sec (cả lần trước), mb (vùng live), tiles, shared, credits, missing_vi}`; `MISSING_VI` đổi ghi chú tiếng Anh sang chữ hiện trên giao diện.
