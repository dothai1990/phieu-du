# preview_char.py

Cập nhật: 2026-12-22

Nạp lại `web/assets/characters/<id>.glb` (hoặc `pigeon.glb` cho `bocau`) trong cảnh sạch (kiểm luôn file), dựng pose Idle0 (cạnh, trước, trên, sau), Walk giữa, Flap giữa (cạnh + trước), Glide (cạnh, trước, trên), Land 9, kết xuất Eevee 900×600 → `data/preview/char_<id>_<Action><frame>_<view>.png`. Chạy `sh pipeline/characters/preview.sh <id...>` (-t 2).

## Liên quan
- `pipeline/landmarks/bl_common.py`.
