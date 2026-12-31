# treegen.py

Cập nhật: 2026-12-19

**Mục đích**: sinh thư viện cây LOD0 (9 loài, 20 biến thể): ống thân/cành đệ quy + thẻ lá + rễ khí sinh/dải rủ/hoa; ghi GLB tự viết (không Blender) + lib.json + vỏ cây 512 px.

## Bản đồ
`Mesh` (tube/card), `limb()` đệ quy, `leafify()`, `strands()`, `roots()`, `build_<loài>()`, `SPECIES`, `write_glb()`, `main()`. Đơn vị mét, +Y lên, thân ở gốc, nghiêng về +X.

## Liên quan
treegen_tex.py (atlas lá, `tile_uv`), data/raw/trees/bark (treegen_fetch.py). Đầu ra: web/assets/trees_models.glb, web/assets/trees/{lib.json,leaf_atlas.png,bark_*}.

## Được dùng bởi
web/src/trees.js (node `<loài>_v<k>`, vật liệu `M_leaf`/`M_bark_<loài>`, `_WIND`, COLOR_0 = tint·AO/200), trees.py (NVAR phải khớp).

## Ghi chú
LOD1 không có file: impostor bake trong trình duyệt (web/src/treeimp.js). Chạy ~1 phút.

## Ghi chú 2026-12-22 (thân liễu "gốc cây cụt")
- Gốc lỗi: (1) màu vỏ: `tint = màu * bright(2,3 liễu)` x 1,275 trong shader -> vỏ trắng xám cháy; nay mỗi loài khai `albedo` (tuyến tính, xám nâu) và `main()` giải `tint = albedo / trung bình tuyến tính của texture / 1,275` ghi vào `lib.json`; (2) rèm lá liễu (`strands`) treo xuống sát 0,9 m, mép dưới phẳng che thân trên ~2 m nên thân trông bị cắt: `strands(trunk=, keep=(bán kính, sàn), ragged=)` chừa khoảng trống quanh thân + đáy rèm lởm chởm; thân liễu cao hơn (th 3,1/3,5/2,7 m) và cành chính to hơn (0,23). Chỉ liễu đổi hình; các loài khác chỉ đổi màu vỏ. `trees.json`/tile không phải dựng lại (chỉ vị trí + h/s/v/yaw, thư viện dùng chung).
- 2026-12-22: `lib.json` ghi nguyên tử (`.tmp` + `os.replace`) với `newline="
"` (LF trên mọi OS) để kích thước trong manifest khớp repo.

## 2026-12-24 (cây thật, dở)
- Sửa lỗi cú pháp `newline="
"` (dòng ghi lib.json bị xuống dòng thật -> file không chạy được).
- `main()`: atlas lá ảnh thật + `leaf_atlas_n.jpg` (lib.json `version 2`, khóa `atlasN`); `leafify` lấy cỡ thẻ từ `TX.TILES` (thẻ nhỏ hơn) và nhân số thẻ `LEAF_DENS` 1,7; rèm liễu 240 dải rộng 0,45 m.
- Đã chạy thử ra thư mục tạm (CHƯA ghi web/assets): glb 8,6 -> 12,57 MB, atlas PNG 2,4 -> 4,4 MB, atlas pháp tuyến 0,31 MB; si 27k -> 36k tam giác, xà cừ 16k -> 22k, phượng 9k -> 12k. Còn làm: AO theo đỉnh bằng lưới mật độ lá, loe gốc/rễ nổi + thân bớt tròn, trees.js/treemat.js đọc `atlasN` (chỉ Cao/Tối đa) + bù alpha theo mip.

## 2026-12-24 (cây thật, vòng 2)
- `crown_ao(T, arrs)`: AO theo đỉnh cho cả vỏ và lá: diện tích thẻ lá rải vào lưới `AO_CELL` 0,55 m, 16 tia (nửa trên + hơi dưới chân trời, trọng số nghiêng về trời; đất chặn tia xuống) cộng độ dày quang học `AO_K` 0,2/m² lá/m³ → `vis`. Hệ số màu: lá `0,5 + 0,72·√vis`, vỏ `0,55 + 0,5·√vis`, rồi chia để trung vị = 0,92 (lá) / 0,85 (vỏ) như AO bán kính cũ (tán dày như si không tối hẳn), kẹp 0,42–1,18 / 0,4–1,1. `leafify` bỏ AO bán kính (chỉ còn `leaf_tint` × ngẫu nhiên).
- Thân bớt "ống": `Mesh.tube` với thân (có `flute`) đọc `STYLE` (main đặt theo `BASE[loài]`): loe gốc `flare·e^(-s/0,55)`, gờ rễ bạnh nhọn hơn (|sin|^0,6), u lồi tần số thấp `bump`; pháp tuyến nghiêng theo dR/ds.
- `surface_roots()`: 4–9 rễ nổi bò ra từ gốc, chìm dần xuống đất (dài 4–6 × bán kính thân; xà cừ/si nhiều nhất). RNG riêng (`7000 + …`) nên tán/cành giữ như trước.
- Atlas lá ghi `.webp` (màu lossy 90, alpha lossless, `exact=True`), xóa `leaf_atlas.png`/`leaf_atlas_n.jpg` cũ trong thư mục ra; lib.json trỏ `.webp`.
- `TREEGEN_ASSETS=<thư mục assets>`: ghi ra chỗ khác (thử trong web root tạm data/work/trees2/web).
- Chạy ~9 phút (AO tia bằng numpy, máy bận).

## 2026-12-25
- Atlas > 2048 (TREEGEN_T=1024): ghi `leaf_atlas_hi.webp` (4096, 3,4 MB) + `leaf_atlas.webp` thu về 2048 cho Thấp; normal atlas giữ cỡ đầy đủ (chỉ Cao/Tối đa nạp); lib.json thêm `atlasHi`.
- Dựng staging: `TREEGEN_ASSETS=data/work/trees_close TREEGEN_T=1024 python pipeline/treegen.py` (~10 phút, không Blender). Hình học giống hệt bản hiện tại (glb 12 788 564 byte).

## 2026-12-29
- `surface_roots`: rễ ngắn hơn 25 % và đầu tù hơn (trước như móng vuốt). CHƯA chạy lại treegen nên `trees_models.glb` chưa đổi; chạy lại thì chạy thêm `python pipeline/treelow.py`.

## 2026-12-30 dựng lại thư viện (rễ nổi ngắn, tù)
- Đã chạy với `TREEGEN_T=1024` (không đặt thì mất `lib.atlasHi`) vào thư mục tạm (`TREEGEN_ASSETS`), so với bản đang dùng rồi mới chép `trees_models.glb` + `trees/lib.json` vào web/assets: 20 biến thể giữ nguyên số tam giác / thẻ / H / R, chỉ rễ nổi đổi (tối đa 1,5 m ở si), atlas giống từng byte, `tree_lowfoliage.json` không đổi. Chạy ~11 phút (vẽ atlas 4096). Không cần Blender. Script: data/work/r1230_trees/{gen.sh,cmp_lib.py}.
