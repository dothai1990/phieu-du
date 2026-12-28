# fetch_textures.py

Cập nhật: 2026-12-19

Tải zip 1K-JPG ambientCG, giữ `_Color` → `<id>_diff.jpg`, `_NormalGL` → `<id>_nor.jpg` ở `data/raw/textures/landmarks/`. Poly Haven bị 503 từ mạng này nên không dùng.

## Bản đồ
- `IDS`: RoofingTiles006, Plaster003, Planks012, Rock030, Grass004, PavingStones092, Bark001, Concrete034, Tiles101.
- `get()` retry; marker `<id>.done`.

## Liên quan
- ambientCG `https://ambientcg.com/get?file=<id>_1K-JPG.zip` (CC0).

## Được dùng bởi
- `bl_common.py` (`std_mats`, tên texture), `docs/research/landmarks.md` (bảng nguồn).
