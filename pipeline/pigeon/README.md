# pipeline/pigeon — bồ câu (rock dove)

Cập nhật: 2026-12-17. Dựng `web/assets/pigeon.glb`: skinned mesh ~1,9k tam giác, dài ~0,355 m (mỏ → đuôi), sải cánh ~0,72 m, gốc ở chân, mặt hướng −Z (glTF), mét. Animation: `Idle`, `Walk`, `Flap` (0,25 s), `Glide`, `Land` (một lần).

## Chạy
```
sh pipeline/landmarks/blend.sh pipeline/pigeon/build_pigeon.py              # -> web/assets/pigeon.glb (~1 MB), data/raw/pigeon/{atlas.png,pigeon.blend}
sh pipeline/landmarks/blend.sh pipeline/landmarks/preview.py pigeon          # ảnh kiểm data/preview/pigeon_<Action><frame>_<side|top|front>.png
python pipeline/landmarks/verify_glb.py web/assets/pigeon.glb
```

## File
| File | Việc |
|---|---|
| `build_pigeon.py` | Atlas lông (numpy), vật liệu, mesh (thân/cổ/đầu/cánh/đuôi/chân), xương, 5 action, xuất glb |
| `preview_pigeon.py` | Phần pigeon của `pipeline/landmarks/preview.py` (được exec trong đó) |
| `_docs/<file>.md` | Mô tả từng file |

## Liên kết
- Dùng `pipeline/landmarks/bl_common.py` (hạ ưu tiên, reset scene).
- Ra: `web/assets/pigeon.glb` → `web/src/pigeon.js` (đọc clip theo tên Idle/Walk/Flap/Glide/Land; `Land` đặt LoopOnce; hướng '-z').
- 19 xương: Root, Body, Spine, Neck1/2, Head, Tail, Wing1-3.L/R, Leg1/Leg2/Foot.L/R. Cánh dựng ở tư thế dang (T-pose), mọi action tự key tư thế đủ (Idle xếp cánh).
- Animation xuất bằng NLA tracks (tên track = tên clip), lấy mẫu từng frame 24 fps.
