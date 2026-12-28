# photomatch_compose.py

Ghép ảnh so sánh "ảnh thật | game" và tính số liệu ảnh theo vùng (trời / nhà / đất).

## Bản đồ
- `python web/tools/photomatch_compose.py <rawdir> <outdir> [variant ...]` — đọc `data/raw/photo_refs/refs.json` (ref có `cam_id`), ảnh game `<rawdir>/<cam_id>_<q>_<variant>.png` (q = high, max).
- `crop_to` cắt giữa ảnh game về đúng tỉ lệ ảnh thật (giữ góc dọc), `fit` đưa cả hai về cao 720 px.
- `stats` — trên sRGB 8 bit: luma (Rec.709) trung bình, contrast = độ lệch chuẩn luma, p2/p98, sat = bão hòa HSV trung bình, rg/bg = tỉ số trung bình kênh R/G, B/G; vùng là dải ngang theo `cam_split` [hết trời, bắt đầu đất] của từng ref (mặc định [0.3, 0.7]).
- Ghi `<outdir>/<cam_id>_<q>_<variant>.jpg`, `<cam_id>_<q>_ba.jpg` (ảnh thật | biến thể đầu | biến thể cuối) khi có ≥ 2 biến thể, `stats.json`; in một dòng mỗi ảnh.

## Liên quan
- `photomatch.mjs` (tạo ảnh game), `photomatch_refs.py` (ảnh thật + refs.json).

## Được dùng bởi
- Chạy tay sau `web/_shots/photomatch/run.sh`.

## Ghi chú
- Dải ngang chỉ gần đúng vùng trời/nhà/đất; so cùng một dải giữa ảnh thật và game nên vẫn có ích. Cần numpy + Pillow.

- 2026-12-24: ghép cả mức `low` (trước chỉ high, max).
