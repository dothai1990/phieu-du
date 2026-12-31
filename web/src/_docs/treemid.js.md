# treemid.js

Cập nhật: 2026-12-19

LOD giữa cho biến thể cây nặng (> 8k tam giác), dựng lúc tải từ mesh LOD0 (không thêm file).

## Bản đồ
- thinLeaves(geo, keep=0.5, grow=1.35): lá là quad 4 đỉnh (0,1,2)(0,2,3); giữ ~50% thẻ theo hash, phóng 1,35 lần quanh tâm thẻ để tán không thưa (diện tích che ~0,9)
- thinBark(geo, trunkH, dropFrac=0.5): chung buffer đỉnh với bản gốc, chỉ đổi index: bỏ nửa số tam giác nhỏ nhất ở trên 1,3·trunkH (cành nhỏ, dưới 1 pixel ở tầm giữa)

## Liên quan
trees.js (gọi; dùng buffer instance riêng aM/bM), treemat.js (vật liệu mid), pipeline/treegen.py (thẻ lá 4 đỉnh/thẻ là giả định; đổi thì sửa thinLeaves).

## Được dùng bởi
trees.js

