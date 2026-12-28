# pipeline/characters — nhân vật chọn được (D19)

Cập nhật: 2026-12-22 (cánh làm lại). Dựng 3 nhân vật có skin + hoạt ảnh `Idle`, `Walk`, `Flap`, `Glide`, `Land` (24 fps): **Chim Lạc** (mặc định), **Hạc**, **Cò trắng**. Nhân vật thứ tư **Bồ câu** là `web/assets/pigeon.glb` (dựng bởi `pipeline/pigeon/`, không dựng lại ở đây). Cùng hợp đồng với pigeon.glb: gốc ở chân, mặt −Z (glTF), mét, 21 xương (Root, Body, Spine, Neck1-3, Head, Tail, Tail2, Wing1-3.L/R, Leg1/Leg2/Foot.L/R), tên clip đúng 5 tên trên.

| id | Tên | dài × sải cánh × cao (rest) | tam giác | glb |
|---|---|---|---|---|
| chimlac | Chim Lạc | 0,89 × 1,6 × 0,78 m | 2,6k | ~0,43 MB |
| hac | Hạc | 1,0 × 2,2 × 1,40 m | 2,7k | ~0,38 MB |
| co | Cò trắng | 0,9 × 1,5 × 0,89 m | 2,6k | ~0,39 MB |

## Chạy (Blender 4.5 -t 2, BELOW_NORMAL; chạy lại được: bỏ qua id đã có glb, `--force` để dựng lại)
```
sh pipeline/characters/build.sh [--force] [chimlac hac co]     # -> web/assets/characters/<id>.glb ; data/raw/characters/<id>/{atlas.png,<id>.blend}
sh pipeline/characters/preview.sh chimlac hac co               # Eevee -> data/preview/char_<id>_<Action><frame>_<side|front|top|back>.png
python pipeline/characters/make_sheet.py chimlac hac co   # -> data/preview/char_<id>_sheet.png
python pipeline/write_manifest.py                               # manifest.files.characters.list (kể cả bocau)
```

## File
| File | Việc |
|---|---|
| `species.py` | Bảng thông số từng loài (cỡ thân/cổ/đầu/mỏ/cánh/đuôi/chân, màu, thông số hoạt ảnh) + hàm vẽ atlas lông (numpy) |
| `build_characters.py` | Dựng mesh (thân, cổ, đầu, mỏ 2 màu, mào/lông cài, cánh 3 phần: mặt cắt cong + lông thứ cấp rời + lông sơ cấp xòe, đuôi, chân), xương, 5 action, xuất glb (texture JPEG q85) |
| `preview_char.py` | Nạp lại glb, dựng pose, kết xuất ảnh kiểm |
| `make_sheet.py` | Ghép ảnh kiểm thành `data/preview/char_<id>_sheet.png` (Pillow; trước/sau: `*_sheet_before.png` là bản cánh tấm cũ) |
| `build.sh`, `preview.sh` | Chạy Blender gọn (-t 2) |
| `_docs/<file>.md` | Mô tả từng file |

## Liên kết
- Dùng `pipeline/landmarks/bl_common.py`. Quy ước xương/pose giống `pipeline/pigeon/build_pigeon.py` (đọc docstring ở đó).
- Ra: `web/assets/characters/*.glb` → `web/src/characters.js` (nạp theo id) → `web/src/pigeon.js` (mô hình + clip). Số tốc độ/va chạm/camera từng nhân vật nằm ở `web/src/config.js` (`CFG.chars`), KHÔNG ở đây.
- Thiết kế Chim Lạc: `docs/research/chimlac.md` (Đông Sơn: mỏ dài, mào, đuôi dài; vòng tròn đồng tâm + răng cưa nhạt trên cánh).
- Hạc: thân trắng, cổ đen có vệt gáy trắng, chỏm đỏ, thứ cấp đen. Cò trắng: toàn trắng, mỏ vàng chóp đen, chân đen bàn vàng, lông lưng dài; khi bay co cổ chữ S.
