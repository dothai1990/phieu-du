# mx.sh / m3x.js
Bảng fps 8 ô (4 góc x Thấp/Cao), 1 lần/ô, thêm lượt vẽ/khung, tam giác, mesh hiện, số tile + MB stream. `NODE=<node.exe> sh tools/mx.sh <cổng> "<cờ thêm>"` (vd `"&stream=0"` cho v1). m3x.js: chờ 4 s, đo 5 s (perfRead), rồi tắt `renderer.info.autoReset` 1 s để cộng lượt vẽ mọi pass chia số khung. Không dùng --fpscap (cần fps thật). Liên kết: [matrix.sh](../matrix.sh), [README](../README.md).
Cập nhật: 2026-12-21 — chờ stream rảnh (tối đa 60 s) trước khi đo.
