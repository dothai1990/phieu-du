# wl_check.py (+ wl_check.mjs)

Cập nhật: 2026-12-19

**Mục đích**: tự kiểm bản port cửa sổ. (1) So `wlayout.windows` với bản port JS độc lập (`wl_check.mjs`, `Math.fround`) trên 300 lô ngẫu nhiên: số gian mỗi tầng + cờ chớp/đèn phải trùng. (2) Mọi ô `data/work/cells/Bldg_*.npz`: seed nằm trên lưới 1/256, min = 0, max = 16383/256 (đã ghim dải cho Draco). In PASS/FAIL.

Chạy: `NODE=<đường dẫn node.exe> python pipeline/wl_check.py`.

## Liên quan
wlayout.py, bldg.py (`pin_range`), web/src/buildingmat.js (công thức gốc).
