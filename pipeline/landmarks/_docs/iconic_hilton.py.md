# iconic_hilton.py

Cập nhật: 2026-12-30 (mới, lm_1229b A)

Mô hình tay khách sạn Hilton Hanoi Opera (node `HiltonOpera`, OSM w37933051, 1999). Trước đây là khối tự động của `procedural.py` (dải cong kem, chớp xanh, không có lầu cửa). Chạy trong Blender; `iconic.py` gọi qua `BUILDERS['HiltonOpera']` (lambda `__import__`, nạp muộn), nên `procedural.build_all(skip=iconic.NODES)` bỏ qua nó.

## Bản đồ
- `FLOORS`: trệt 5,2 m cửa vòm + 6 tầng 3,3 m cửa chữ nhật.
- `hilton(k, pts)`: vật liệu `M_IcoHiltonYellow` (vàng bơ nhạt, Plaster003) + `M_IcoGraniteDark`; `iconic.facade` cho cả dải cong (bay 3,8, trụ áp tường, mái mansard đá 3,2 m không cửa mái); lầu lớn ở cạnh nhìn về tây bắc (`front_edge(pts, (-0.72, 0.69))`, mũi nhìn ra quảng trường Nhà hát) + lầu nhỏ ở đầu đông (`(1, -0.1)`).
- `_tower(k, F, H, big)`: khối nhô (2,4 m, ăn 4 m vào nhà) cao hơn cánh 5,5 m (nhỏ: 2 m); vòm lớn khung trắng qua tầng 2–6 với cột cửa sổ nhỏ, tấm bầu dục trơn (chỗ biển hiệu, không chữ D25); 2 cặp cột trắng khổng lồ trên bệ, diềm mái + trán tam giác (`k.tent` sống mái chạy vào nhà, tam giác trắng phía trước); cửa kính tối; chân + bồn granite đen trước lầu lớn.

## Nguồn
- Commons: `File:Hilton_Hanoi_Opera_hotel.JPG` (PD), `File:Khách_sạn_Hilton_Hanoi_Opera,_Hà_Nội_002.JPG` (CC BY-SA 4.0), `File:Bride&Bridegroom_at_HiltonHanoiOpera.PNG` (CC BY-SA 3.0). Ghi chép: `docs/research/landmarks.md` mục "Khu phố Pháp".

## Liên quan
- `iconic.py` (`facade`, `front_edge`, `P`, `arch`, `K`), `iconic_nhahatlon.py` (nhà bên cạnh).

## Được dùng bởi
- `iconic.py` `BUILDERS['HiltonOpera']` → `build_landmarks.py` (ngân sách tam giác `BUDGET_HAND`, mặc định 25k).

2026-12-30: cửa sổ trong hốc vòm của `_tower` đặt ở mặt d=0,05: trước bị tấm nền hốc che mất kính + đố.
- 2026-12-30 (r1230_lm, vòng 5): khối tháp `_tower` dùng `M_IcoHiltonCream` (kem nhạt hơn cánh vàng bơ, theo ảnh HiltonOpera/01).
