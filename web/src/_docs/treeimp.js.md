# treeimp.js

Cập nhật: 2026-12-19

bakeImpostor(renderer, parts): vẽ mô hình LOD0 từ 8 hướng (cao 25°) vào 2 atlas (albedo sRGB, pháp tuyến model-space), ô 160 px; trả kích thước quad. Chạy 1 lần lúc tải (~20 biến thể).

## Liên quan
trees.js, treemat.js.

## 2026-12-24 (nhấp nháy cây ở xa)
- Atlas impostor nay có mipmap (`generateMipmaps`, `LinearMipmapLinearFilter`). Trước đây không mip: cây ở 120–250 m bị thu nhỏ 2–4 lần, mỗi điểm ảnh lấy texel ngẫu nhiên, ngưỡng alpha 0,5 làm tán lốm đốm đổi theo từng khung (TAA rung camera nửa điểm ảnh, hoặc khi bay) = "ra xa thì nháy", tán thưa nên trông như cây "hiện ra" khi lại gần.
- `export MIP` (đọc `?impmip=0` = cách cũ, để so A/B); `treemat.js` dùng nó để bù alpha theo mức mip.
