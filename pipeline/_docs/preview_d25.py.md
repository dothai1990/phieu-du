# preview_d25.py

Cập nhật: 2026-12-19

**Mục đích:** Kiểm D25: ảnh Eevee cận cảnh dãy cửa hàng sát hồ từ city.glb → `data/preview/d25_shops.png` (+ `d25_shops2.png`), để soát không còn chữ đọc được.

**Lưu ý:** Dùng: `blender -b -t 3 --python pipeline/preview_d25.py`. Dựng từ npz các ô (glTF importer lỗi với city.glb đã xuất).

## Bản đồ
- `main()`: nạp ô, đặt camera, render.

## Liên quan
- `preview_near.py` (dùng lại phần dựng cảnh), `texgen.py`, `kit.py`

## Được dùng bởi
- Kiểm tra thủ công sau khi đổi biển hiệu
