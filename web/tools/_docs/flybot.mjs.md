# flybot.mjs (tools)

Cập nhật: 2026-12-31

Bot bay kiểm cả vùng (ý từ "Bike Around NYC": robot tự đi khắp thành phố tìm chỗ kẹt/hỏng, agent khác sửa). Phía node: chia ô, mở server + Chrome headless, nạp `flybot_page.js` vào game đang chạy, ghi kết quả, lập báo cáo. Chạy qua `flybot.sh` (giữ khoá GPU): [flybot.sh.md](flybot.sh.md). Cách kiểm từng loại lỗi: [flybot_page.js.md](flybot_page.js.md).

## Đường bay
- Ô stream: 72 ô trong `region.json` (rect 200 m), cắt theo tầm chim tới được (bbox dữ liệu lùi 40 m).
- v1 (`?stream=0`): cùng hình chữ nhật dữ liệu chia 3x3 ô (`v1:i_j`), nạp lại trang một lần.
- `--quick`: 8 ô rải 3x3 điểm + 2 ô v1.
- Trang mở với `?autostart=1&dpr=1&q=<q>&region=<id>`: `dpr=1` khoá độ phân giải (game không tự hạ), khung hình bị chặn ở vsync.

## Kết quả `web/_shots/flybot/<run>/`
- `tiles/<ô>.json` (mỗi ô xong = một mốc, ghi nguyên tử; `<ô>.try` = {n, s}: hỏng 2 lần thì bỏ qua trong lượt đó, lượt chạy sau (`FLYBOT_SESSION` khác) thử thêm 1 lần), `shots/*.jpg` (640x360, vòng hồng = điểm lỗi).
- `report.json` {config, stats, issues[id, kind, severity 1-100, tile, stream, x, y, z, metric, note, mesh, shot], worstPerf (20), perf[]}.
- `summary.md` (bảng theo loại, 30 chỗ tệ nhất, 20 góc chậm nhất; cột `max ms` = khung lâu nhất trong 18 mẫu), `sheet.jpg` (ảnh tổng), `roads.json`, `config.json`.
- `z` là mét cảnh web (+nam). Mở đúng chỗ trong game: `?autostart=1&x=..&y=..&z=..&yaw=..`.

## Bản đồ
- kế hoạch ô (`plan`, `pending`), `report()`, server + Chrome (CDP, lỗi console), vòng ô (`window.__fb.tile`), mã thoát 0 / 3 / 2.

## Ghi chú
- Tự đặt ưu tiên BELOW_NORMAL (Chrome + server thừa hưởng). Chỉ tắt Chrome do chính nó mở (taskkill theo PID).
- `stats.cpuOther` = % CPU của chương trình KHÁC lúc đo ô (CPU cả máy trừ Chrome của bot qua CDP `SystemInfo.getProcessInfo` và tiến trình node này; `serve.mjs` bị tính vào "khác"). > 25 % trung vị → báo BUSY. `cpuBusy` (cả máy) vẫn lưu; kết quả cũ không có `cpuOther` → ms chỉ so tương đối. GPU do chương trình khác dùng không đo được.
- `report()` chạy `classify` ([flybot_kinds.mjs.md](flybot_kinds.mjs.md)) và gộp `ghost-collider` (gặp lại ở mỗi lần nạp trang) thành 1, không cộng số lần.
- Lỗi 404 `assets/places/<vùng>/places.json` là đường dò mặc định của `places.js`, bỏ qua.

## Liên quan
- `web/serve.mjs`, `web/src/{player,world,stream}.js`, `flybot_data.py`, `flybot_kinds.mjs`, `gpulock.sh`.
- Kiểm cấp pipeline (không trùng): `pipeline/check_onroad.py`, `check_poles.py`, `check_trees.py`, `check_tiles.py`, `seam_check.py`.
