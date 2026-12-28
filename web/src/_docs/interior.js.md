# interior.js

Cập nhật: 2026-12-23

**Mục đích**: "phòng giả sau kính" (interior mapping, kiểu Spider-Man / UE5 Matrix) cho cửa sổ: nhìn qua kính thấy một căn phòng hộp có phối cảnh đúng theo góc nhìn — tường sau, tường hai bên, sàn, trần, 2 khối đồ đạc, khung tranh (không chữ, D25) hoặc cửa trong, rèm kéo hở / rèm lá hạ độ cao ngẫu nhiên, đèn bật/tắt, ban ngày tối hơn mặt tiền. Toàn bộ là toán (không texture, không lấy mẫu thêm).

## Bản đồ
- `INT_ON`: quyết định 1 lần lúc tải trang = mức chất lượng lúc vào (`wantedQuality()`) khác Thấp; `?int=0/1` ép. Thấp: mọi chuỗi GLSL rỗng (không tốn biên dịch, Android nhẹ). Đổi Thấp -> Cao lúc chạy: cần tải lại trang mới có phòng; Cao -> Thấp: tắt bằng `uInt`.
- `intU` uniform: `uInt` (1 ở Cao/Tối đa), `uIntDim` (ánh sáng ban ngày trong phòng so với mặt tiền, mặc định 0,32, `?intdim=`), `uIS0..2` = rect uv 3 mảnh atlas `interior_dark / interior_blind / interior_panes` (meta.json `swatches`).
- `setInteriorQuality(q)` (facadeatlas.js gọi khi đổi chất lượng), `setInteriorSwatches(meta)` (facadeatlas.js gọi sau khi đọc meta).
- GLSL `intRoom(q, hs, d, s, e, lit0, blind0, out em)`: q = điểm trên kính tính từ tâm ô cửa (m), hs = nửa cỡ ô cửa, d = tia nhìn trong hệ tường (x dọc tường, y lên, z vào phòng), s = hạt giống cửa. Phòng: rộng 2,6–4,2 m (≥ cửa + 0,8), sâu 2,8–5 m, sàn dưới bậu cửa, trần trên đầu cửa 0,25–0,6 m. Trả màu (albedo đã nhân `uIntDim` + giảm theo độ sâu) và `em` = ánh đèn (16 % phòng bật đèn; cửa near mảnh `interior_panes` 75 %).
- `intDirWall(vp, dX, dY)`: tia nhìn trong hệ tường cho mặt tiền xa (pháp tuyến từ đạo hàm vị trí, trục y = hướng lên thế giới, trục x đổi dấu theo chiều tăng u). Phải gọi ở luồng điều khiển đồng nhất (main).
- Chuỗi móc: `INT_DECL` (khai báo), `INT_FAR_VIEW` / `INT_FAR_ATWIN` / `INT_FAR_STORE` / `INT_FAR_APPLY` (buildingmat.js), `INT_NEAR` (facadeatlas.js, sau `map_fragment`, có `#ifdef USE_MAP`).

## Liên quan
- web/src/buildingmat.js — qua: chuỗi `INT_*` chèn vào `FACADE` (atWin/atRun/atFinish) và thân main (`gIV`), uniform `intU`. Phòng chỉ vẽ trên cửa ảnh atlas (khe A, chế độ cửa sổ), mờ dần về ảnh theo khoảng cách (e 0,035–0,11 m/điểm ảnh ≈ 55–180 m). Phản chiếu Fresnel = `GLASS_REFL` sẵn có (trọng số `gGlR`).
- web/src/facadeatlas.js — qua: `INT_NEAR` trong `useAtlasOnNear` (vật liệu `M_facadeAtlas`), `setInteriorSwatches(meta)`, `setInteriorQuality(q)`; `NEAR_GLASS` lấy `gIntW` làm trọng số phản chiếu, `gIntEm` cộng vào phát sáng.
- pipeline/winunit.py — qua: mặt phẳng nội thất của khối cửa 3D dùng mảnh `interior_*` (uv phủ cả rect theo chiều ngang, chiều dọc có thể là rect con ngẫu nhiên khi cửa thấp hơn mảnh: phòng lệch nhẹ theo chiều cao, chấp nhận).
- web/src/config.js — qua: `wantedQuality()` (chỉ đọc).

## Được dùng bởi
buildingmat.js, facadeatlas.js

## Ghi chú
- Mặt tiền xa: trọng số phòng = phủ ảnh × `gPWw` × (trong `glass_rect` của ô, hoặc đoán kính tối nếu ô không có rect) × (điểm ảnh tối trong ảnh) → khung/song cửa sáng trong ảnh vẫn giữ.
- Cửa near: khung phòng lấy từ đạo hàm màn hình của uv (chính xác cho quad phẳng); hạt giống = tâm ô cửa trong toạ độ thế giới (làm tròn 0,5 m).
- Không có atlas (`?atlas=0`) thì không có phòng (cửa vẽ thủ tục giữ như cũ).
