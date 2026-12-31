# gi.py

Cập nhật: 2026-12-23

**Mục đích**: nướng sẵn ánh sáng nảy 1 lần của nắng (D31, "kiểu Lumen" lúc dựng) → thuộc tính đỉnh float `_GI`. Đơn vị: độ rọi so với nắng chiếu thẳng, đã nhân hệ số phản xạ của tường/đất nảy sáng (tường 0,5, đất 0,3), CHƯA nhân màu bề mặt nhận. Giá trị: 0 (mái thoáng) … ~0,05–0,15 (tường râm đối diện tường nắng phố hẹp), tối đa ~0,4.

**Cách tính** (numpy, tất định, cùng raster độ cao 1 m `hmap.npz` của ao.py): raster độ cao bóng nắng `S` (điểm (x,y,z) có nắng khi z ≥ S); raster pháp tuyến tường (gradient mặt nạ nhà đã làm mờ); mỗi đỉnh bắn 16 hướng × bước của ao.py: tường đầu tiên gặp có độ sáng = 0,5 · lambert(nắng lên tường đó) · tỉ lệ có nắng (2 độ cao, thử ở ô trống trước tường); dải trên chân trời theo góc cao nhất; tường nhìn thêm đất dưới chân trời (0,3 · sin(độ cao nắng) · tỉ lệ đất có nắng dọc tia) và chân tường đối diện. Trọng số cos theo pháp tuyến (tường: nửa nhìn ra ngoài; mái/đất: sin²; mặt dưới ban công: chỉ đất).

**Nắng**: đọc `sunAzimuthDeg`/`sunElevationDeg` trong `web/src/config.js` (mặc định 250°/18°). Nắng cố định trong game nên nướng theo nắng mặc định; đổi nắng → phải dựng lại tile (`_gen_id` và dấu vân tay step_tiles có băm nắng). Web làm mờ `_GI` khi nắng lệch > 5–20° (`web/src/gi.js`).

**Near/Detail** (`facade=True`): pháp tuyến nướng = pháp tuyến ra ngoài của tường gần nhất (chỉ theo vị trí) nên các góc chung vị trí cùng giá trị → không tách đỉnh near.

## Bản đồ
`baked_sun`, `_shift`, `prep` (S + pháp tuyến tường, cache trong hm), `outward_normals`, `gi_points`, `bake(hm, pos, facade)` → (ao, gi).

## Liên quan
ao.py (raster, `STEPS/NAZ`, `ao_points`, `corner_normals`), build_city.py (`soup_to_object`). Web: glTF `_GI` → `_gi`, đọc ở web/src/gi.js + buildingmat.js `setupAO`.

## Được dùng bởi
build_city.py

- 2026-12-24 NẮNG SÁNG: trời DaySkyHDRI067B (ambientCG CC0, 2K 3,7 MB / 4K 13,7 MB; mặt trời đo 39,34°, lệch tâm 0,01°), nắng sunAzimuthDeg 110 / sunElevationDeg 39.3 (9 giờ sáng ngày xuân phân ở Hà Nội), sunColor 0xffe2bc. Cân sáng để bóng cây/nhà tối rõ (~2,5 lần): envIntensity 2.0→1.1, hemi 0.25→0.12, gi.js gik 1.6→1.0, fogColor 0xa3b1bd. Đo trời: `node data/work/rebuild_1224/exr_sun.mjs <exr>`; khảo sát 144 trời: data/work/rebuild_1224/hdri_survey.py + hdri_fetch.py. Bản cũ config: data/work/rebuild_1224/config.before_sun.js. Ảnh kiểm bóng: web/_shots/sun_1224/cmp.jpg.

## 2026-12-31 t1231_bake: cờ `BAKE_GI2` (mặc định TẮT)
- `BAKE_GI2=1`: nảy lần 2. `prep2(hm)` tính raster độ rọi nảy-1 trên ô tường (điểm thấp ≤ 2 m, điểm cao 0,6 H; lan vào trong nhà bằng `_dilate`) và ô đất trống (0,1 m, ngửa lên); `gi_points(..., e1=)` cộng phần tường/đất bị tia gặp tự phản xạ (ρ·E1). Cùng đơn vị `_GI` như v1 → web không đổi.
- `bake_points(hm, pts, nrm)`: nướng mỗi cặp (điểm, pháp tuyến) duy nhất một lần (chính xác vì bake theo điểm); dùng khi V2.
- `FINE` = `BAKE_GI2=1 BAKE_FINE=1` → build_city gọi `bakefine.refine` cho Bldg_ (chậm, chưa đề nghị).
- `tag()` = chuỗi vân tay: tắt cờ = đúng chuỗi cũ `(110.0, 39.3)`; bật thêm `|gi2` / `|fine`.
- Chi tiết, số đo: data/work/t1231_bake/README.md. Bản gốc: data/work/t1231_bake/bak/gi.py.
