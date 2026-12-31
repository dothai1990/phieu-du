# check_wires.py

Cập nhật: 2026-12-31

**Mục đích**: liệt kê mọi dây điện đi ngang qua lòng đường và báo dây kéo chéo / quá dài / không neo. Thuần Python, chỉ đọc `data/work/<vùng>/tiles/*/prep.pkl`; tự tính hình học (không dùng luật của `wires.py`).

**Cách chạy**: `python pipeline/check_wires.py [--region ha-noi] [--work DIR] [--tiles 0_-3,-1_-3] [--gen wires.py] [--out f.json] [--worst 10]` (Windows: `set PYTHONIOENCODING=utf-8`). `--gen` = chạy bản `wires.py` khác (bản đã dựng tile đang chạy: `data/work/t1231_wirecross/live/wires.py`). Thoát 1 nếu còn dây BAD. Cả vùng ~12 phút khi máy bận.

- Ghi mọi đường dây vẽ ra: `wires.cable` (lớp xa), `clutter.pline` (lớp gần), cùng cửa sổ / `own` / `clip` như `tilebuild.step_wires`.
- "Qua đường" = đoạn nối 2 đầu (≥ 2 m, nhìn từ trên) cắt tim đường có bó vỉa hoặc phố đi bộ. Dây chạy dọc một phố khác, lướt qua miệng ngõ thì không tính.
- BAD: lệch pháp tuyến > `MAX_OFF` 20°, hoặc dài > (lòng đường + `LEN_PAD` 7 m)/cos 20°, hoặc đầu dây không trên cột/giá (≤ 1,1 m) hay mép nhà (≤ 0,8 m).
- `--out`: `total`, `by_src`, `crossings` (ô, hàm vẽ, 2 đầu toạ độ cảnh, góc so với phố, dài, rộng, neo), `spans_diagonal` (cặp cột hai bên đường; chỉ tham khảo, dây của cặp đó đã được `wires.route` bẻ góc).

## Liên quan
wires.build / road_poles / cable, clutter.pline, groundgen (road_w, KERBED, is_crossing), tiles.rect_of. Được dùng bởi: người chạy tay (chưa gắn vào makeregion).
