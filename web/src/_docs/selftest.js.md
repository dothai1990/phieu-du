# selftest.js

Cập nhật: 2026-12-23

?selftest=1: kiểm tự động hạ cánh, đi, cất cánh, chặn tường, camera cần lò xo, trần độ cao, mặt hồ, đi trên mặt cầu, lao xuống hồ, điều khiển D26. Ghi kết quả vào window.__selftest và tiêu đề trang.

## Bản đồ
- runSelfTest(app)
- Các kiểm tra: scene, lands-on-roof, lands-on-ground, walks-on-ground, takes-off, wall-blocks-bird, camera-arm-pulls-in, camera-not-in-wall, camera-back-to-wall-free (lưng sát tường, 4 góc nhìn, không cắt tường và không chôn trong hình học), lands-on-ThapRua-islet, lands-on-CauTheHuc-deck, walks-5m-on-CauTheHuc-deck (đi 5 m theo cả hai hướng, không rơi, bước nhảy y < 0,15 m), altitude-cap, lake-surface-holds, lake-dive-low / lake-dive-high (lao -17 m/s với khung 50 ms ở từng chất lượng, y >= mặt hồ + 0,09, không bị reset), hover-holds-position (không phím: trôi < 0,2 m trong 3 s, hoạt ảnh Flap), decelerates-to-hover, w-forward-s-backward, strafe-sideways-no-turn (A/D đi ngang, hướng giữ nguyên, nghiêng), diagonal-normalised, walk-strafes, mouse-steers-bird, free-look-orbits, free-look-release-returns-behind (thả chuột trái: không giật, 1,1 s sau camera về sau lưng)
- Chạy bằng `?autostart=1&selftest=1&q=low` (input phải bật; bơm `input.dx`, `input.lookHeld`)

## Liên quan
- world.js, player.js, config.js, probe.js, stage.js (setQuality)

## Được dùng bởi
- main.js (nạp khi có ?selftest)

## Ghi chú
- Dùng mesh gốc ẩn `Bldg_*`/`Ground_*` (va chạm) nên tên vẫn khớp sau khi gộp tile.

- (2026-12-19, D27) mục 9: `edge-fly-outward-stays-inside` (4 biên, W 10 s, không bao giờ ra ngoài, tới sát <15 m, pressed), `edge-strafe-no-jitter` (W+D dọc biên, sai phân bậc 2 < 0,02 m, x dao động < 1 m), `edge-no-hint-inside`, `edge-walk-outward-stops` (đi bộ ra biên đông dừng < 6 m). Tổng 30 check PASS q=low (cần `autostart=1`).

## D19 (Cập nhật: 2026-12-21)
- Thêm `character` (đủ 5 clip, không phải chim tạm, đúng `?char=`). Ngưỡng theo cỡ lấy từ `player.P`: `lift` = `P.headH`; hệ số `fk = fly.fwd/14`, `sk = fly.strafe/6`, `wk = walk.speed/1,7` nhân vào các ngưỡng quãng đường/tốc độ (đi bộ >=1,5, W >=5, ngang >=3, chéo >=5, bổ nhào -12, dừng ở biên <6 m); khoảng cách tới tường = 1,35 bán kính. Không nới điều kiện nào khác.
- Chạy: `?autostart=1&selftest=1&q=low&char=<id>` (31 kiểm, PASS cả 4 nhân vật 2026-12-21).

## D18 (Cập nhật: 2026-12-21)
- Với `?stream=1`: đầu bài gọi `streamPrepare(app)`, cuối bài gọi `streamChecks(app, check)` (streamtest.js).

## D18 S3 (2026-12-21)
- Mặc định chạy nhóm stream (cần `?stream=0` để chạy v1 31 bài).

## Thời gian tải (Cập nhật: 2026-12-23)
- `window.__selftest.loadMs` = thời gian tải game (từ lúc mở trang tới `app.ready`, trước bài kiểm đầu), `testMs` = thời gian chạy các bài. Dòng `ready after` của `tools/shot.mjs --selftest` là lúc CẢ selftest xong (90–240 s), không phải thời gian tải.

## nan-guard-keeps-finite (Cập nhật: 2026-12-28)
- Bài 10 (trước `player.spawn(CFG.spawn)` cuối): spawn y=NaN phải ra vị trí hữu hạn; đặt `pos.y = vy = NaN` giữa chừng phải quay về trạng thái hợp lệ và camera hữu hạn. Chưa chạy trọn selftest; logic tương đương đã chạy bằng eval (data/work/nan_1228/eval_real.js).
