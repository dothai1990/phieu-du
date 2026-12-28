# build_iconic.py

Cập nhật: 2026-12-25 (vòng 3 công trình: LOD, texture nhỏ, 4 mô hình điểm)

Chạy trong Blender: dựng riêng các công trình của `iconic.py` → `data/work/landmarks/iconic.glb` (Draco) + `iconic_stats.json` (tam giác theo node, byte) + ảnh kiểm `data/preview/landmark_<Node>.png`.

## Chạy
`blender -b -t 3 --python pipeline/landmarks/build_iconic.py -- [--no-preview] [Node ...]` (giữ khóa `data/work/.blender.lock`). Env `ICONIC_OUT` đổi chỗ ghi.

## Bản đồ
- `main`: `iconic.build_all(ONLY)` → `finish()` → đếm tam giác → `C.export_glb` → nếu không `--no-preview` thì `previews`.
- `previews`: trời Nishita + nắng 45°, nền xám, Cycles CPU 3 luồng 24 mẫu + khử nhiễu (không dùng GPU: máy chung iGPU). Camera 3/4 từ phía mặt chính (`FRONT`, hướng trùng `iconic.py`).

## Liên quan
- `iconic.py`, `bl_common.py`, `iconic_cmp.py` (ghép ảnh thật).
## Ánh sáng ảnh kiểm (2026-12-24)
- Như game: trời HDRI `data/raw/hdri_survey/exr/DaySkyHDRI067B_1K.exr` (cường độ 0,55), nắng ấm 0xffe2bc, phương vị 110°, cao 39,3°, AgX, phơi sáng −0,35 (ảnh cũ quá sáng).

## Vòng 3 (2026-12-25)
- `FRONT` thêm 4 mục điểm; `CLOSE` = {Nha48HangNgang: 15 m, ChuaLyTrieu: 20 m}: máy ảnh nhắm vào mặt trước của khung bao (lô ống sâu / cổng nhỏ) thay vì tâm.
