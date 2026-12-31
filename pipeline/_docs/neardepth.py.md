# pipeline/neardepth.py

**Cập nhật: 2026-12-31** (t1231_depth)

## Vai trò
Chiều sâu ngang tầm phố cho lớp near (nhà ống / nhà cổ / tập thể): những chỗ shader chỉ VẼ phẳng. Thêm vào `Near_<ô>_NoCol` (vật liệu `paint` / `iron` / `glass`, không thêm node hay lượt vẽ). Cửa sổ lõm, ban công, chuồng cọp, mái hiên, máy lạnh, biển, hàng trong tiệm đã có sẵn ở `neardetail` / `winunit` / `signage` / `shopgoods`; nhà hiện đại (`modernfacade`) và Pháp (`frenchdepth`) không đụng.

**Cờ `NDEPTH=1`** (biến môi trường lúc build, MẶC ĐỊNH TẮT; tắt = `Near_*` như cũ, đã so số tam giác với bản live). Cờ nằm trong `gen` của tile (`build_city._gen_id`).

## Bản đồ
- `shop_bay`: 2 trụ (nhô 15–22 cm; 22 % đá tối, 18 % gạch men kem, còn lại màu tường) + dầm ngang (nhô 0,7×) + bậc thềm; ~30 % tiệm đang mở có cửa xếp dồn một bên. Đoạn mà `signage.edge_life` đã bày hàng / cửa cuốn: trụ theo đầu đoạn, dầm trên hộp cuốn (gh−0,65); đoạn chỉ vẽ: theo lề và đỉnh cửa của shader (`wlayout.shop_rect`). Bỏ qua lô có tầng trệt lùi (`_rec`) và POI công cộng (6).
- `door`: cửa đi nhà cổ và tường hông / sau (chỉ khi thoáng): 2 má, lanh tô, 2 cánh đặt sát tường, ô kính trên, bậc.
- `hoods`: ô văng bê tông trên cửa sổ thật (tấm nhô 24–42 cm); theo lô: 30 % không, 45 % từng cửa, 25 % dải liền mỗi tầng. Lô có chuồng cọp: không. Lô có ban công tấm: chỉ tầng trên cùng.
- `lot_depth`: điều phối; dòng rng riêng `seed*1000+9901`. `STATS` = số lượng và tam giác theo loại.

## Liên kết
- Gọi bởi: `pipeline/neardetail.py lot_detail` (`DP.ON`), sau mọi phần khác.
- Đọc: `edge["_w"]` (`wlayout.windows`), `wn["_built"]` / `wn["_unit"]` (do `neardetail.window_units`; `_unit` nay ghi cho mọi kiểu nhà), `lot["_fs"]`, `lot["_mod"]`, `lot["_rec"]`.
- Dùng chung nhịp với shader `web/src/buildingmat.js` (dải cửa hàng tầng trệt). Đổi shader = xem lại `shop_bay`.
- `pipeline/build_city.py`: trong `GEN_FILES`.
- Đo / so ảnh: `data/work/t1231_depth/README.md`.
