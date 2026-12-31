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

## Cập nhật: 2026-12-29 (main): `build_inputs` thêm file danh mục công trình và dữ liệu mặt tiền
- `build_inputs(rc)` giờ tính thêm 2 file: `rc.landmarks['inventory']` (zone.py bỏ các toà nằm trong danh mục) và `data/raw/facades/<id>.json` (facadestyle đọc).
- Lỗi trước đây: 12-29 chỉ đổi `inventory.json` (để bỏ các toà khách sạn Metropole). `tile_state` vẫn thấy cả 72 ô 'đã dựng' nên makeregion bỏ qua bước dựng. Kết quả là khối kính vẫn đè lên Metropole, và `features/landmarks.glb` không được chép lại, nên game vẫn hiện Nhà thờ và Bưu điện cũ.
- Lưu ý: chỉ đổi `web/assets/landmarks.glb` thì vẫn không làm ô thành cũ. Muốn chép sang `regions/<id>/features/` thì phải chạy bước dựng, hoặc chép tay vào cả stage lẫn live.

## 2026-12-31: ROOFCOL trong `tile_state`
Ô có `tile.done` còn bị coi là cũ khi `roofobs.stale` (dấu `roofcol.json` ≠ cờ/sidecar đang bật). Cờ tắt + ô chưa đánh dấu: không đổi gì (72/72 ô ha-noi không lệch). Lưu ý riêng: theo mtime, 72 ô ha-noi đã "cũ" từ trước (vd wires.py 30/12 18:03 mới hơn tile.done 14:14).
