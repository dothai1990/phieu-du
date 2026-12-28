# web/tools/

Cập nhật: 2026-12-18

Công cụ kiểm tra game (không phải code game).

| File | Việc |
|---|---|
| `mx.sh` `m3x.js` | Như matrix.sh nhưng 1 lần/ô và thêm lượt vẽ/khung (renderer.info cộng mọi pass), tam giác, mesh hiện, số tile stream: `sh tools/mx.sh <cổng> "&stream=0"` |
| `ab.sh` `q.sh` `p.sh` `matrix.sh` `*_eval.js` | Đo hiệu năng, A/B cờ URL, bảng fps 8 ô ([README.md (mục "Đo hiệu năng")](README.md (mục "Đo hiệu năng"))) |
| `walldetail_pack.py` | Tải ảnh ambientCG (CC0) và xếp mảng texture `assets/walldetail/` cho walldetail.js ([_docs/walldetail_pack.py.md](_docs/walldetail_pack.py.md)) |
| `photomatch_refs.py` `photomatch.mjs` `photomatch_compose.py` `photomatch_site.py` | So ảnh thật: tìm/tải ảnh Commons có tọa độ, kiểm chỗ đặt camera theo OSM, đặt camera game đúng chỗ + thử màu trên uniform, ghép "thật | game" + số liệu ([_docs/photomatch.mjs.md](_docs/photomatch.mjs.md), [_docs/photomatch_site.py.md](_docs/photomatch_site.py.md), [_docs/photomatch_refs.py.md](_docs/photomatch_refs.py.md), [_docs/photomatch_compose.py.md](_docs/photomatch_compose.py.md)) |
| `shot.mjs` | Mở game bằng Chrome/Edge không giao diện qua DevTools: chụp ảnh, chạy `--selftest`, đo fps `--measure=N`, `--eval` ([_docs/shot.mjs.md](_docs/shot.mjs.md)) |
| `grade_refs.py` | D31: tải ảnh màu tham chiếu Wikimedia (Hồ Gươm, phố Hà Nội) về data/raw/grade_refs/ (chỉ để máy, kèm refs.json tác giả/giấy phép) và in thống kê màu (độ sáng, điểm đen/trắng, bão hòa, cân R/G B/G) để so ảnh game ([_docs/grade_refs.py.md](_docs/grade_refs.py.md)) |
| `profile_eval.js` | Đoạn JS chạy trong trang qua `shot.mjs --eval=@tools/profile_eval.js`: thời gian từng pass (composer, bóng, phản chiếu) + số tam giác. ([_docs/profile_eval.js.md](_docs/profile_eval.js.md)) |
| `tris_eval.js` | Đoạn JS chạy trong trang (`--eval`): tam giác + draw call theo nhóm mesh trong khung nhìn. ([_docs/tris_eval.js.md](_docs/tris_eval.js.md)) |
| `cpu_eval.js` | Đoạn JS chạy trong trang (`--eval`): thời gian CPU mỗi khung theo phần (cập nhật, cỏ, vẽ). ([_docs/cpu_eval.js.md](_docs/cpu_eval.js.md)) |
| `m.js` | Đoạn JS đo fps trong trang (bản đầu); dùng bởi các script đo. ([_docs/m.js.md](_docs/m.js.md)) |
| `m2.js` | Đoạn JS đo fps trong trang, có ghi khung giật. ([_docs/m2.js.md](_docs/m2.js.md)) |
| `m3.js` | Đoạn JS đo dùng bởi matrix.sh: chờ 4 s rồi đo 5 s, trả avg/p95/max. ([_docs/m3.js.md](_docs/m3.js.md)) |

## Đo hiệu năng (tổng quan)
- `ab.sh <port> <q> <cam> "<&cờ=...>"`: một dòng perf (có danh sách khung giật) cho so sánh A/B: cờ `trees=0 refl=0 ao=0 post=0 grass=0 shadow=0 dpr=<n> adapt=0 warm=0 tmidtris=1000000000`.
- `q.sh`: như ab.sh nhưng rút gọn (không in spikes). `p.sh "<url>" [giây]`: avg/p95/max + thời điểm khung giật.
- `matrix.sh <port> [lần] ["&cờ"]`: bảng 4 góc (overview street thaprua thehuc) x Thấp/Cao, mỗi ô chờ 4 s sau khi sẵn sàng rồi đo 5 s (`m3.js`). Đóng Chrome khác trước khi đo.
- `profile_eval.js` (thời gian từng pass composer/bóng/phản chiếu + tam giác), `tris_eval.js` (tam giác + draw call theo nhóm mesh trong khung nhìn), `cpu_eval.js`, `m.js`/`m2.js`/`m3.js` (đo trong trang).

## Liên kết
- Gọi URL game do `web/serve.mjs` hoặc `setup/play.py` phục vụ, đọc `window.__app` / `window.__selftest` do `web/src/main.js`, `web/src/selftest.js` đặt.
- `prof2.js` — Lượt vẽ + ms từng pass (shadowMap, gương, RenderPass, hậu kỳ) sau khi stream rảnh, kèm bảng mesh hiện theo lớp.
- `attachprof.js` — Đo khựng khi gắn tile: thời gian từng bước attach/BVH + byte tải GPU mỗi khung khi bay qua biên ô ([_docs/attachprof.js.md](_docs/attachprof.js.md)).
- `prof3.js` — Lượt vẽ chỉ tính mesh TRONG khung nhìn (pass chính) theo lớp: roofprops, tile Bldg/Ground theo vật liệu, near, cỏ...
- `cpu2.js` — CPU ms mỗi khung của stage.render / stream.update / near / roofProps / shadowMap + fps sau khi stream rảnh.
