# bikes_place.py

Cập nhật: 2026-12-24

Đặt xe máy cho 1 tile → `bikes.json` {bikes:[{t,x,y,z,ry,c,p?}], info}. Thuần Python. Luật: chỉ trên vỉa hè đường có bó vỉa, trước mặt nhà trong 14 m; mỗi bên đường chia khối 6 m tính từ đầu way, khối đầy/rỗng theo hạt riêng (tỉ lệ theo lớp POI: ăn uống 0,62 > cửa hàng > khách sạn/văn phòng > công cộng; không POI theo cấp đường) → không phụ thuộc cửa sổ tile; mỗi dãy kết thúc bằng khe 0,8–2 m (lối đi). Góc 70–98° với bó vỉa, 12 % khối xiên 55–72°, vỉa hẹp thì xiên tới 30°; cách 0,76–0,9 m; 70 % đầu xe vào nhà. Vỉa hè có dải đi bộ (mặt nhà detail) y=0,15; còn lại xe vắt qua mép apron có `p` (ngóc đầu/chúc). Bỏ từng xe khi chạm cây, cột, nhà, đường khác, vạch qua đường, cỏ, nước. Giữ xe có tâm trong tile.

- `place(prep, rect, poi, trees, poles)`, `write_tile(rc, t, wd, td)` (móc tile mode, BIKES=0 tắt), `obstacles(dirs)`, CLI thử: `python pipeline/bikes_place.py data/work/ground/ha-noi/tiles -1_-3 out.json`.

## Được dùng bởi
build_city.tile_export (hook gửi main, chưa áp)
- 2026-12-29: nửa rộng đường lấy `G.road_w(r)/2` (2 chỗ: lưới đường và xếp xe) thay `G.ROADS[hw]`.
- 2026-12-30: `obstacles` đọc thêm `lamps_debug.json` (xe máy né cột đèn).
