# photomatch.mjs

So ảnh thật (2026-12-24): mở game MỘT lần cho mỗi mức chất lượng, đặt camera đúng chỗ chụp ảnh thật (ẩn chim, đóng băng chim), chờ tile tải xong rồi chụp một PNG cho mỗi biến thể màu.

## Bản đồ
- Tham số: `--base=<url game>/ --q=high|max --views=<json> --out=<thư mục> [--variants=<json>] [--size=1600x900] [--settle=7] [--only=id,..] [--extra=&cờ=..]`.
- `views.json`: `[{id, x, z, agl, yaw, pitch, fov}]` — x/z mét theo pipeline/geo.py; `agl` = cao mắt trên mặt đường: tia thẳng đứng từ `rayY` (mặc định 6 m, dưới mái) xuống qua `app.world.raycast`; không trúng gì thì bắn lại từ y 60 (2026-12-24: bắn từ 60 m làm camera Hàng Da đứng trên mái nhà 9,8 m). Sau đó bắn một tia lên: `over` = khoảng cách tới vật trên đầu (−1 = trời trống; số nhỏ = đứng trong nhà / dưới mái hiên), in ra log cùng `groundY`; yaw theo game (0 = bắc, 90 = tây, tức yaw = 360 − hướng la bàn); fov = góc dọc (độ).
- `variants.json`: `[{name, grade:{lift,contrast,wb,green,saturation,warm,vignette}, ae:{key,..}, exposure, fogMul}]`; khóa thiếu = giá trị game. Đặt thẳng vào uniform của `stage.output` (lớp chỉnh màu), `stage.exposure.opts` (+ `reset`), `stage._fogBase`/`scene.fog.density`. Không sửa file nào.
- `HOOK` (chạy trong trang): thay `player.update` (chim đứng im) và `player.updateCamera` (camera đặt tay, `adaptNear`, tắt sương rìa, ẩn chim); `window.__pmGrade(v)` đặt biến thể.
- Mỗi view: chờ ≥ 2 s + `stream.idle()` (tối đa 90 s) + `settle` giây (mắt thích nghi, TAA), rồi mỗi biến thể chờ 4,5 s và chụp `<id>_<q>_<variant>.png`.

## Liên quan
- `web/_shots/photomatch/run.sh` — giữ khóa GPU, chạy server, gọi script này cho từng mức.
- `photomatch_compose.py` — ghép ảnh thật | game và tính số liệu.
- `photomatch_refs.py` — tìm/tải ảnh thật, ghi refs.json.

## Được dùng bởi
- `web/_shots/photomatch/run.sh`.

## Ghi chú
- Luôn headless, giữ giới hạn khung (máy dùng chung). Dựa vào `window.__app` (main.js): `player`, `stage.output.uniforms`, `stage.exposure`, `stream.idle()`, `world.raycast` — đổi tên ở đó thì sửa HOOK.

## Chống NaN khi dùng `agl` (Cập nhật: 2026-12-28)
- View có `agl` (cao hơn mặt đất) mà tia xuống không trúng gì (trên hồ: nước KHÔNG phải collider; hoặc ô chưa tải) từng để `c.y` = undefined -> camera NaN -> khung đen + "Độ cao NaN m". Giờ: hỏi `world.groundBelow(x, 60, z, 0, 120, 0.6)` (đất/ván cầu hoặc mặt nước), không có nữa thì `waterY` nếu `overWater`, cuối cùng 0; ghi `over = -2` (đã dùng dự phòng) + console.warn.
- Tư thế không hữu hạn thì giữ camera game và log `BAD-POSE <id>`; URL của view đầu dùng y=30 nếu view không có `y` (trước đây `y=undefined`).
- Cẩn thận: 4 view cũ (bridgeAppr, bridgeSide, lake15, dthLow20) đều nằm trên mặt hồ; bridgeSide (70,-245) rơi vào tán cây nên ảnh tối, cần dời view.

**Cập nhật: 2026-12-29**: dọn hồ sơ Chrome tạm. Lúc khởi động xoá các thư mục `hg-shot-*`/`hg-pm-*` trong os.tmpdir() cũ hơn 3 giờ (đổi tên được mới xoá — Chrome còn giữ file thì Windows không cho đổi tên, nên không đụng lượt đang chạy); hồ sơ của chính lượt chạy bị xoá ở `finally`, `process.on('exit')`, và SIGINT/SIGTERM (taskkill /T Chrome rồi xoá). Lượt bị `taskkill /F` thì lượt sau dọn. Khoá GPU: dùng `tools/gpulock.sh` ([gpulock.sh.md](gpulock.sh.md)).
