# make_sheet.py

Cập nhật: 2026-12-22

Ghép ảnh `data/preview/char_<id>_*.png` (do `preview_char.py` kết xuất) thành `char_<id>_sheet.png`: 3 cột, ô 450×300, thứ tự Idle (cạnh/trước/trên/sau), Walk, Flap (cạnh/trước), Glide (cạnh/trước/trên), Land. Chạy `python pipeline/characters/make_sheet.py chimlac hac co` (Pillow, không cần Blender).

## Liên quan
- `preview_char.py` (nguồn ảnh).
