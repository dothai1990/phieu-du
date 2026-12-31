# iconic_toathuongtham.py

Cập nhật: 2026-12-29 (mới, lm_1229b A)

Mô hình tay Tòa Thượng thẩm, tức Palais de Justice cũ (node `ToaThuongTham`, OSM w704134579, 1906), toà vàng ngay phía nam Tòa án Nhân dân Tối cao mới (`iconic.toa_an`). Trước đây là khối tự động `procedural.py`. Chạy trong Blender; `iconic.py` gọi qua `BUILDERS['ToaThuongTham']` (lambda nạp muộn).

## Bản đồ
- `toa_thuong_tham(k, pts)`: `iconic.facade` tường vàng, trệt 5,8 m cửa vòm trên nền cao 1,6 m + tầng 5,6 m cửa chữ nhật chớp xanh, trụ áp tường, mansard đá 4 m. Mặt chính = cạnh nhìn về nam (phố Lý Thường Kiệt): khối giữa nhô 4 m (`iconic.pavilion`) rộng ≤ 24 m, 6 cột lớn, diềm, trán tam giác (`k.tent` + 2 tấm tam giác), 9 bậc thềm. Hai đầu mặt chính: mũ mansard cụt cao hơn mái.

## Nguồn
- Ảnh gallery `web/assets/places/ToaAnToiCao/01.webp` (thấy toà vàng sau hàng cột toà mới); kiểu Palais de Justice 1906 theo mô tả ở `docs/research/landmarks.md` mục "Khu phố Pháp". Chi tiết mặt nam chưa có ảnh riêng: `verify`.

## Liên quan
- `iconic.py` (`facade`, `pavilion`, `columns`, `stairs`, `front_edge`), `iconic.toa_an` (toà mới phía bắc).

## Được dùng bởi
- `iconic.py` `BUILDERS['ToaThuongTham']` → `build_landmarks.py`.
