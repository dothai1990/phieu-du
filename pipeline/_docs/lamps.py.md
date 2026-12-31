# lamps.py

Đèn đường: chỗ đặt + mesh. Được dùng bởi `wires.py` (`lamp_points`, `build`, `oq_pole`).
- 2026-12-30: tạo mới (review phố 1229: không có đèn đường). `place(roads, buildings, bounds, lake, poles, clear, oq_road)` → đèn: `arm` (cột thép xám xanh ~9 m, cần cong) trên primary/secondary/tertiary 27–33 m; `street` (6,4 m) trên residential và phố rộng phố cổ (tertiary) 30–36 m; `lantern` (cột gang 3 lồng đèn) phía hồ của Đinh Tiên Hoàng / Lê Thái Tổ / Hàng Khay (mẫu 20–25 m, mỗi mẫu thứ 3 sang bên kia = `arm`). Phố cổ hẹp < 7 m hoặc residential: không cột đèn (`pole_lamp` gắn trên cột điện).
- Luật: sau lề `KERB_W + 0,5` m, ngoài mặt đường/vạch qua đường, cách tường ≥ 0,5 m, cách cột điện ≥ 1,6 m; hai đèn < 12 m → bỏ cái ưu tiên thấp (không tham lam, không phụ thuộc cửa sổ). Rng theo id way. `draw` / `pole_lamp` = mesh nướng ít tam giác (vật liệu atlas) trong `Wire_`.
- Sửa file này: nằm trong `build_city.GEN_FILES` và `tilebuild.trees_gen`.
- 2026-12-30: cột đèn né thân cây OSM `TREE_GAP` 1,2 m (`_trees`; nút cây trên nhựa thì chừa cả dải kerb+0,8..2,6 m mà `trees.off_road` sẽ dời tới). Bớt mặt: cột 4–5 cạnh, cột `street` một thân, cần 2–3 đoạn, `pole_lamp` 1 đoạn, đèn gang bỏ 2 đốt. Sửa `trees.off_road` thì sửa `_trees` theo.
