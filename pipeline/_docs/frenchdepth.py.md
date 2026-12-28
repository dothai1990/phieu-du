# pipeline/frenchdepth.py

**Cập nhật: 2026-12-28 (agent, review_1228 mục 1)**

## Vai trò
Cho nhà kiểu Pháp (mọi lô `typ == T_FR` không `whole`: lô dữ liệu kit Pháp + lô Pháp theo typology) chiều sâu thật và mái thật. Tất định theo `lot["seed"]` (rng riêng `seed*1000+8803`, không đụng rng của bldg). `FDEPTH=0` = không đổi gì (dùng cho bản dựng "trước" khi so A/B). Thiết kế + cách đo: `data/work/french_1228/README.md`.

## Bản đồ
- `build(S, lot, expo, BG)` — móc từ `bldg.gen_lot` (khối `[frenchdepth]`, thay chỗ gọi `lot_roof`): `walls()` rồi mansard 55 % (lô ngói lồi) / 80 % (còn lại) nếu diện tích ≥ 60 m², H ≥ 6 m và vòng lùi hợp lệ; trả True = đã vẽ mái (bldg bỏ `lot_roof`), False = bldg vẽ mái cũ (mái dốc 4 phía / phẳng).
- `walls(S, lot)` — lớp city, mặt tiền (`kind` FRONT, đoạn lộ `segs`): chân tường 0,5 m; trụ tầng trệt giữa các ô cửa (vòm: nhô 26 cm từ đất, luật vòm = `fkit==1` và `fract(seed*0.731) < 0.4`, L ≥ 14; thường: nhô 10 cm từ 0,5 m), bỏ trụ nếu cạnh có `lot["_rec"]` (massing2 lùi mặt tiền); gờ trệt 0,38 m nhô 24 cm; gờ sàn mỗi tầng nhô 12 cm; trụ áp tường (đầu + mỗi 2 ô nếu nb ≥ 4, như `frUpper` của shader) nhô 13 cm + đầu trụ; gờ mái 2 bậc (18 cm, 50 cm). Màu viền = tường pha 55 % kem trắng; `ex` = `(seed, T_FR + 8*K_TRIM, floorH, L)` → shader tô như viền.
- `layout(L)` — bố cục ô của shader French (buildingmat.js facade0).
- `offset_ring(ring, ds)` — lùi từng cạnh vào trong `ds[i]`; None nếu lật cạnh / tự cắt / diện tích < 30 %.
- `mansard(S, lot, rr)` — dốc dưới 70° (lùi 0,9–1,2 m, cao 2,4–3 m, cộng trên H tường), cạnh `cut` (giáp lô anh em cùng nhà) = tường lửa đứng; mặt trên kẽm phẳng; đặt `lot["rtype"]=RT_TILE`, `_rcol`, `_slope`, `_mansard` (rooftop.place / stair_box bỏ qua; roofedge bỏ máng xối).
- `dormers(S, lot, rr)` — cửa mái theo cột cửa sổ (mỗi ô nếu bw ≥ 3 m, không thì cách 1), tránh góc hông; ~13 tam giác/cái.
- `near_crowns(N, lot, e)` — lớp near: đá khoá (lô cửa vòm, luật shader `fract(seed*0.433) < 0.45`), không thì tầng 1 trán tam giác (`fract(seed*0.29) < 0.5`) hoặc mái hắt có con sơn, tầng 2 mái hắt. Cần `wn["_unit"]` do `neardetail.window_units` ghi (khối `[frenchdepth]`).
- `STATS` — đếm lots / mansard / dormers / tris / crowns.

## Liên kết
- Gọi bởi: `pipeline/bldg.py gen_lot` (khối `[frenchdepth]`), `pipeline/neardetail.py` (import + 2 khối `[frenchdepth]`).
- Đọc: `pipeline/roofedge.py lot_roof_edges` (`_mansard` → return).
- Shader: `web/src/frenchfacade.js` FR_DEPTH (bóng tiếp xúc cùng vị trí trụ/gờ; `?fdepth=0`).
- GEN_FILES: `pipeline/build_city.py` (đổi file này = dựng lại mọi ô).

## Cập nhật: 2026-12-28 (main): luật mái mansard
- Mái mặc định giữ ngói hoặc mái bốn mặt (bldg `lot_roof`). Chỉ lô Pháp lớn mới có mansard: diện tích ≥ `MANSARD_AREA` 800 m² và cao ≥ `MANSARD_H` 12 m, và chỉ một nửa số đó (`MANSARD_P` 0,5).
- Lý do: ảnh thử (web/_shots/french_1228/cmp_ttRoof25.jpg) cho thấy mansard xám thay ngói đỏ ở Tràng Tiền trông tệ hơn. Nhà Pháp ở Hà Nội phần lớn lợp ngói đỏ, mansard đá chỉ có ở công trình lớn như Nhà hát Lớn.
- Luôn rút `rr.random()` dù có mansard hay không, để giữ nguyên chuỗi số ngẫu nhiên của cửa sổ mái.
