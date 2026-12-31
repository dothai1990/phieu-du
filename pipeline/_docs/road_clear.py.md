# road_clear.py

Cập nhật: 2026-12-31

**Mục đích**: giữ lòng đường (nhựa + bó vỉa) ra ngoài nhà và công trình biểu tượng (lỗi flybot `object-in-road` / `road-under-building`). Thuần Python + numpy.

## Dùng
1. `node pipeline/landmarks/solid_cells.mjs web/assets/landmarks.glb data/raw/landmarks/ha-noi/solid_cells.json` (khi glb công trình đổi)
2. `python pipeline/road_clear.py [--region ha-noi]` -> `data/raw/landmarks/<vùng>/road_clear.json`, in số trước/sau (~3 phút)
3. Dựng lại tile. Phải chạy lại 1-2 khi đổi OSM, mô hình công trình hoặc inventory.

## Cách làm
- Đầu vào là OSM thô (mọi snapshot + tile), KHÔNG phải prep.pkl -> chạy lại ra cùng file; tính toàn vùng nên không lệch mép ô.
- Vật cản: lưới 0,5 m gồm vòng nhà (bỏ id/vòng tròn công trình thay, mái `roof`, `layer` khác 0) + ô đặc thấp của mô hình công trình.
- Mỗi đường có bó vỉa (không cầu): mẫu mỗi 1 m, tìm các khoảng trống ngang; Viterbi chọn khoảng để không đổi phía liên tục; làm mượt; dịch tối đa 5 m, hẹp tới 2 m; đường `service` bị tường chắn giữa tim -> đoạn đó thành `footway`. Nút chung dịch cùng nhau.
- File ra: `{ways: {id: {n, p0, pieces: [{pts, w, hw}]}}}`. `osmdata.load_roads()` áp (mảnh đầu giữ id, mảnh sau id*100+k); `groundgen.road_w` đọc `w`. `n`/`p0` không khớp (OSM mới) -> bỏ qua mục đó.

## Liên quan / được dùng bởi
osmdata.py (đọc road_clear.json), check_onroad.py (`Occupancy`, `overlap`, `raw_elements`), build_city.py + tilebuild.py (băm road_clear.json vào gen id). Kết quả: `data/work/t1231_lmroad/README.md`.
