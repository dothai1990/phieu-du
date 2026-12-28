# attachprof.js
Cập nhật: 2026-12-23
Đo khựng khi gắn tile: chạy trong trang qua `node tools/shot.mjs "http://127.0.0.1:<cổng>/?autostart=1&q=low|high&cam=fly[&attach=v0]" "" --fpscap --eval=@tools/attachprof.js`.
## Bản đồ
- bọc `gl.bufferData/bufferSubData/tex*/linkProgram` (byte + ms tải lên GPU mỗi khung) và `renderer.render` (ms CPU của render)
- `stream.prof = []` từ lúc dịch chim tới (100, -140) (gắn tile lúc chờ cũng được ghi), rồi bay bắc 9 s (giống bài `w1b-no-hitch-crossing-tiles`)
- trả JSON: frames, max, p95, over50, `labels` (max/sum ms theo nhãn bước attach / tên mesh BVH), `top` 6 bước lâu nhất, `maxStep`, `maxBvh`, `grows`, `worst` 8 khung dài nhất kèm việc chạy trong khung đó
## Liên quan
- src/stream.js (`prof`, nhãn bước), src/batch.js (`attachSteps`)
## Được dùng bởi
- chạy tay khi sửa khựng (D18)
