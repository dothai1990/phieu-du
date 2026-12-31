# prof.js

Cập nhật: 2026-12-31

Bảng đo tải `?prof=1` (vòng maxperf): GPU ms từng lượt vẽ, khung/giây, lượt vẽ, tam giác, cỡ ảnh vẽ, DPR, mức; nút "Chép" chép một khối chữ để người chơi dán lại cho mình.

## Bản đồ
- `installProf(app)`: main.js nạp động (`import('./prof.js')`) chỉ khi `?prof=1` → tắt thì không tốn gì. Trả `{ read, text, ext }`, gán `app.profRead()` (số của cửa sổ 1 s gần nhất) và `app.profText()` (khối chữ như nút Chép).
- Đo bằng `EXT_disjoint_timer_query_webgl2`; máy không có thì đo CPU ms mỗi lượt (bảng ghi "CPU ms (máy không đo được GPU)").
- Cách bọc (lúc cài, không sửa file khác): `stage.render` (gốc = nhãn `other`, đếm khung, `info.reset()` vì `info.autoReset=false` → lượt vẽ/tam giác là của cả khung), `renderer.shadowMap.render` tách gọi từng đèn → `shadow1..4` = từng tầng CSM (`shadow` = đèn đơn ở Thấp/Cao), `app.lake.high.onBeforeRender` = `mirror`, mỗi pass của composer theo đối tượng stage (`main` RenderPass, `ao`, `contact`, `taa`, `aa`, `godrays`, `dof`, `bloom`, `exposure`, `post`). Pass/mặt hồ mới (đổi mức) được bọc ở khung sau (`hookLate`).
- Truy vấn thời gian không lồng được: đoạn con mở ra thì đóng truy vấn của cha, xong thì mở lại → mỗi nhãn là thời gian RIÊNG (vd `main` không gồm bóng + gương mà three vẽ bên trong). Kết quả đọc trễ vài khung, bỏ khi `GPU_DISJOINT`. Tối đa 400 truy vấn chờ.
- Dynres: khi bật prof thì `stage._gpuT.paused = true`, prof điền `stage._gpuT.ms` = tổng GPU của khung (một lúc chỉ chạy được một truy vấn).
- Khung chép: `gpu`, `url`, `q dpr pr scale buffer window`, `frame ms fps cpuRender gpuSum calls tris`, mỗi dòng `nhãn ms calls`, `dynres`.

## Liên quan
- `web/src/stage.js` (GpuFrameTimer, dynres, `dynInfo`), `web/src/maxfx.js` (CSM), `web/src/water.js` (gương).
- Đo trên máy: `data/work/t1231_maxperf/run.sh` + `prof_eval.js`.

## Được dùng bởi
- `web/src/main.js` (nạp khi `?prof=1`).
