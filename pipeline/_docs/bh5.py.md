# bh5.py

Cập nhật: 2026-12-22

**Mục đích**: công tắc `BH5` (biến môi trường `BH5=0` tắt mọi thứ "bỏ hoàn hảo": dùng dựng ảnh "trước") + hàm `warp(pos)` làm méo nhẹ vỏ nhà theo TỌA ĐỘ THẾ GIỚI (nghiêng tường tới 0,5 % chiều cao, gợn 1 cm, đường viền mái nhấp nhô ±10 cm; z<=0 không đổi).

## Bản đồ
- `ON`, `warp(pos)` (numpy N×3), `warp_pt(x,y,z)`, `warp_props(props)` (đồ mái cùng một phép méo, hạ 2 cm).
- Gọi qua `citygen.Soup.save(path, warp=True)` (Bldg/Near/Detail trong `build_city.step_cells/step_nearcells` và `tilebuild.step_cells`) — npz đã méo nên city.glb, near_detail.glb, tile và ảnh preview giống nhau.

## Vì sao theo vị trí
Chỉ phụ thuộc (x,y,z): đỉnh chung của hai lô kề nhau, và chi tiết near gắn trên tường, dịch cùng nhau → không hở khe, dựng 1 tile riêng = dựng trong khối. Không thêm tam giác.

## Liên quan
citygen.py (Soup.save), build_city.py, tilebuild.py, rooftop.py (props), preview_bh5.py. Không đổi hợp đồng thuộc tính (`_AO _BA _BL _EL`).

## Được dùng bởi
bldg.py, winunit.py, roofedge.py, styles/hanoi.py (đọc cùng biến `BH5`).
