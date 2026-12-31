# build_landmarks.py

Cập nhật: 2026-12-30 (lm_1229c)

Dựng 4 công trình từ đường viền OSM + số đo trong `docs/research/landmarks.md`, xuất `web/assets/landmarks.glb` (Draco, ~6,4 MB, ~50k tam giác; Tháp Rùa ~25k).

## Bản đồ
- `islet` (đảo viền đá + cỏ), `tree`, `horn`, `ridge_orn`, `railing`.
- `build_thap_rua` chỉ là vỏ: tính vòng đảo + gốc tháp rồi gọi `thaprua.build` (xem `_docs/thaprua.py.md`), `build_the_huc` (chỉ tính trục theo way OSM rồi gọi `thehuc.build_bridge`, xem `_docs/thehuc.py.md`), `build_ngoc_son` (2 tòa, Đắc Nguyệt Lâu, Trấn Ba Đình, tường sân, cây), `build_thap_but` (gò, tháp, Đài Nghiên).
- `tree` dùng thẻ lá alpha (`Builder.card`, vật liệu `M_LeafCard`) như cây thành phố, không còn quả cầu lowpoly; bụi quanh Tháp Rùa cũng là thẻ lá.
- `thehuc.build_bridge` vẫn tạo `CauTheHuc_DeckCollider` (24 đoạn hộp mỏng 5 cm ngay dưới ván, theo vòm cầu); web coi mesh có tên chứa "Collider" là vô hình nhưng va chạm. Đắc Nguyệt Lâu (trong `build_ngoc_son`) = `thehuc.dac_nguyet_lau`, cổng đầu cầu bờ (trong `build_thap_but`) = `thehuc.dai_nghien`.
- Cổng Đài Nghiên dùng `M_PlasterAged`; Tháp Rùa có vật liệu riêng `M_TR*` (texture vẽ thủ tục).
- `main`: sau xuất glb vá `M_LeafCard`, `M_ReedCard_NoCol`, `M_TuftCard_NoCol` thành alphaMode MASK (`glb_patch`) rồi gọi `write_manifest.main()` để byte trong manifest khớp file. Cần `data/work/tex/leaf.png` (bước `tex` của build_city).
- `main`: root empty đặt ở tọa độ Blender thật.
- `main`: sau 4 công trình cũ thêm `iconic.build_all()` (12 nhà tay) và `procedural.build_all(vùng)` (ưu tiên 1–3 còn lại). `LANDMARKS_OUT` ghi ra chỗ khác và KHÔNG ghi manifest; chỉ ghi manifest khi ra đúng `web/assets/landmarks.glb`.

## Liên quan
- `osm.json`, `geo.to_blender`, `bl_common.py`, `thaprua.py`, `thaprua_tex.py`, `thehuc.py`, `thehuc_tex.py`.

## Được dùng bởi
- `web/src/main.js` (thêm vào cảnh), `manifest.json`, `verify_glb.py`, `preview.py`.
## Ngân sách tam giác (2026-12-24)
- `enforce_budget(root, limit)`: nhà tay 25k (Metropole 40k, Nhà Hát Lớn 30k), nhà tự động 8k. Vượt → gộp đỉnh trùng + gộp mặt đồng phẳng (không đổi hình); vẫn > 1,15× → Decimate collapse các mesh lớn (dự phòng).
- In `NODE_TRIS {node: [trước, sau]}` và ghi `<OUT>_stats.json`.
- Thử nghiệm: luôn đặt `LANDMARKS_OUT=data/work/landmarks/landmarks.glb` (mặc định ghi vào web/assets).

## LOD + texture nhỏ (vòng 3, 2026-12-25)
- `make_lod(root, ratio=0.25)`: mỗi node gốc có 2 con `<Node>_LOD0` (mọi mesh cũ, đổi cha, không đổi hình) và `<Node>_LOD1` (bản sao giảm). Mesh tên chứa "Collider" và mesh vật liệu `M_Grass` ở lại con trực tiếp của gốc (luôn vẽ / va chạm). Tên mesh LOD1 = `<tên>_L1` (đuôi `_NoCol` giữ ở cuối: `<x>_L1_NoCol`).
- `_cull`: thẻ lá/sậy giữ ngẫu nhiên 40 % (hạt giống = tên node); khối đặc: hàn đỉnh, bỏ mảnh rời < 0,35 m (không thấy từ 180 m), gộp mặt đồng phẳng 2°; còn > 1,1× mục tiêu thì Decimate collapse (tỉ lệ ≥ 0,12) các mesh > 40 mặt.
- `tex_cap(name)`: ảnh > giới hạn bị thu nhỏ khi xuất (`bl_common.shrink_images`, cache `data/work/landmarks/tex_small/`): ảnh thường 512, mặt Tháp Rùa (`face*`, `inner*`, `plain*`) 768, normal 256; thẻ lá/sậy (alpha) và biển chữ (< 1024) giữ nguyên.
- Env: `LANDMARKS_LOD=0` tắt LOD, `LANDMARKS_LOD_RATIO` (mặc định 0.25). `<OUT>_stats.json` khi có LOD = `{budget, lod: {node: [tam giác LOD0, LOD1]}, shrunk: {ảnh: [px cũ, px mới]}}`.
- Web: `web/src/main.js` `landmarkLods()` bọc mỗi cặp trong `THREE.LOD` (LOD1 từ 180 m, mesh LOD1 `userData.renderOnly`).

- 2026-12-29: `BUDGET_HAND['Metropole']` 40000 -> 48000 (balconies + sash bars on ~700 windows; avoids the decimate pass).
- 2026-12-29 (lm_1229c): `build_ngoc_son`: mái đền dùng vật liệu riêng `M_TempleRoof` (ngói âm dương nâu xám, mono) qua `S = dict(S, roof=...)`; `M_RoofTile` giữ nguyên cho mái đỏ kiểu Pháp.

2026-12-30: thêm vá `M_LeafCardLit` = MASK, một mặt (pháp tuyến tùy chỉnh, chỉ bản thẻ quay về người xem được vẽ).
- 2026-12-30 (t1230 lmtex): `main()` gọi `C.weather(roots)` sau budget (in `WEATHER_TRIS`), xuất `vcol=C.LM_TEX`; `tex_cap`: `Stucco_lm_*` 512 (nhám 256). `LM_TEX=0` = bản 2026-12-29. Chi tiết data/work/t1230_lmtex/README.md.
