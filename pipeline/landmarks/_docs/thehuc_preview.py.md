# thehuc_preview.py / thehuc_cmp.py

Cập nhật: 2026-12-19

`thehuc_preview.py`: dựng riêng cầu + 2 cổng (không xuất glb) rồi render Eevee các góc theo mét cục bộ cầu (side, sideclose, whole, deck, deckrail, gate, gatefront, end, shoredeck, under) → `data/preview/thehuc_v_<góc><HUC_TAG>.png`. Chạy: `blender -b -t 4 --python pipeline/landmarks/thehuc_preview.py -- [góc ...]` (đặt `HUC_TAG=_i3` để thêm hậu tố).
`thehuc_cmp.py <hậu tố> [n ...]`: ghép ảnh thật | ảnh dựng → `data/preview/thehuc_cmp_<n><hậu tố>.png` (1 cạnh cầu, 2 mặt cầu, 3 cổng, 4 đầu cầu bờ, 5 toàn cầu, 6 lan can, 7 cổng từ cạnh, 8 nhìn về bờ). Ảnh thật lấy từ `data/raw/landmarks/refs/thehuc/`.
