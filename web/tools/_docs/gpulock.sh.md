# gpulock.sh (tools)
Cập nhật: 2026-12-29

Khoá GPU dùng chung cho mọi script chụp (shot.mjs / photomatch.mjs / flickrun.mjs / mx.sh...). Một thư mục khoá: `<repo>/web/_shots/.gpu.lock`. Hàm sh để `source` (Git Bash `sh`), không cần gói thêm.

## Cách lấy khoá GPU (mẫu cho script mới và brief agent)
```sh
. /d/Users/thaidv/ho-guom-3d/web/tools/gpulock.sh   # hoặc ". web/tools/gpulock.sh" khi cwd = gốc repo
GOT=0; PORT=8860
cleanup() { <tắt server cổng $PORT>; [ $GOT = 1 ] && gpu_unlock; }
trap cleanup EXIT INT TERM
gpu_lock web/_shots/.gpu.lock 20 say; GOT=1        # chờ, tự lấy lại khoá mồ côi, ghi owner
... chụp (--fpscap, cổng trống) ...
```
- `gpu_lock [dir] [poll_s] [say]`: dir mặc định `<repo>/web/_shots/.gpu.lock`; dir tương đối được đổi thành tuyệt đối NGAY lúc lấy và lưu vào `GPU_LOCK_DIR`, nên `cd web` sau đó không làm `gpu_unlock` trỏ sai chỗ (lỗi cũ: `rmdir web/_shots/.gpu.lock` sau `cd web` hỏng im lặng → khoá mồ côi). `say` in "gpu lock busy HH:MM" mỗi lần chờ. Đặt `GPU_LOCK_GOT=1`.
- `gpu_unlock` (không đối số): chỉ xoá khoá do shell này lấy (`GPU_LOCK_GOT=1`), kiểm `pid=` trong owner; `rmdir` hỏng thì in "rmdir ... FAILED" ra stderr và trả 1. Có đối số `dir` thì xoá dir đó (dùng trong test).
- File `owner` trong thư mục khoá: `pid=` (pid Windows của shell script, đọc `/proc/$$/winpid` — `$$` của MSYS không phải pid Windows), `msyspid=`, `image=` (tên exe lúc lấy), `start=`, `host=`, `cmd=` ($0).

## Khi nào khoá bị coi là mồ côi (stale) và bị lấy lại
1. Có owner: pid MSYS không còn (`kill -0`) VÀ pid Windows không còn trong `tasklist` hoặc đã thuộc exe khác (pid bị dùng lại). Kiểm pid MSYS vì `sh -c '...; lệnh cuối'` exec lệnh cuối → pid Windows đổi nhưng pid MSYS giữ.
2. Không có owner (script cũ chỉ `mkdir`/`rmdir`): khoá cũ hơn `GPU_LOCK_STALE_MIN` phút (mặc định 10) VÀ không có tiến trình nào khớp `shot.mjs|photomatch|flickrun|serve|hg-shot-|hg-pm-|--headless` (đọc qua `powershell Get-CimInstance Win32_Process`).
- Không chắc (không đọc được tasklist / danh sách tiến trình) → coi như chủ còn sống, không lấy.
- Lấy lại nguyên tử: `mv -T` khoá sang `.gpu.lock.stale.<pid>`, so lại mtime + owner, khác thì trả về; giống thì xoá và in `gpu lock: reclaimed stale ... (<lý do>)` ra stderr.
- Script cũ (mkdir/rmdir không owner) vẫn chạy song song được: khoá của chúng chỉ bị lấy theo điều 2.

## Bản đồ
- `_gpu_winpid`, `_gpu_image`, `_gpu_alive`, `_gpu_shot_running`, `_gpu_stale`, `_gpu_reclaim`, `gpu_lock`, `gpu_unlock`.

## Kiểm thử
- 2026-12-29 trên thư mục khoá tạm (không đụng khoá thật): pid chết → lấy lại; pid sống (explorer) → giữ, `gpu_unlock` từ chối; pid bị exe khác dùng lại → stale; không owner + mới → giữ; không owner + 20 phút + còn tiến trình chụp → giữ; + không tiến trình → lấy lại; `sh -c` exec lệnh cuối → vẫn sống; `taskkill /F` shell giữ khoá → lấy lại; `cd` rồi `gpu_unlock` → đúng chỗ; rmdir hỏng → có log.

## Được dùng bởi
- data/work/rebuild_1224/run.sh, web/_shots/show_1228/shoot.sh, shoot_lm.sh, web/_shots/light_1225/run4.sh, data/work/quick_1228/run.sh, data/work/french_1228/shoot.sh, data/work/shops_1228/shoot.sh, data/work/poles_1228/shoot.sh.
- Script cũ hơn (data/work/*, web/_shots/*) còn `until mkdir ... .gpu.lock` kiểu cũ: vẫn chạy, nên chuyển dần sang helper.
- Skill `dung-dia-danh` (luật cứng) trỏ tới file này.

## Liên quan
- shot.mjs / photomatch.mjs / flickrun.mjs (tự dọn hồ sơ Chrome tạm, xem _docs của chúng).
