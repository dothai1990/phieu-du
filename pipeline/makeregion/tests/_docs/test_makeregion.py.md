# test_makeregion.py

Cập nhật: 2026-12-23

**Mục đích**: kiểm offline phần logic của makeregion.

**Bản đồ**: `Resolve` (tên → ha-noi qua cache, điểm xa → không trùng, góc bbox → "inside area bbox"), `Config` (0,4 km = 2×2, style dự phòng, frame ha-noi cho Văn Miếu = tile -10..-9 × -1..0, tâm ha-noi → mọi tile dùng chung, mép ha-noi → một phần dùng chung), `Markers` (marker, fp, tiến độ + file `.cancel`), `Plan` (lan "after heights", ha-noi osm xong và không ghi gì), `Publish` (đổi thư mục, giữ prev, chặn fp sai/ha-noi/bản hỏng), `Hooks` (glb rỗng hợp lệ, đọc GEN_FILES).

**Lưu ý**: test resolve cần cache đã có (chạy CLI online một lần). Test so vùng truyền `regions=[ha-noi]` để không phụ thuộc vùng khác đã có trong `pipeline/regions/`. Publish test tạo thư mục tạm trong `data/work/` (cùng ổ với web/assets).

## Liên quan
`../cli.py`, `../steps.py`, `../regioncfg.py`, `../publish.py`, `../hooks.py`
