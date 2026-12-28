# preview_bh5.py

Cập nhật: 2026-12-22

**Mục đích**: ảnh Eevee kiểm "bỏ hoàn hảo", dựng nhà TRONG BỘ NHỚ (không ghi cells), trước/sau: `BH5=0|1 blender -b -t 2 --python pipeline/preview_bh5.py -- <tag> [street roof oblique towers]` → `data/preview/bh5_<tag>_<view>.png` (before = BH5=0). Cần `data/work/prep.pkl` + cells Ground/Side có sẵn.

## Bản đồ
`Scene` (lô + lưới + vật liệu preview, `cell(c)` dựng Bldg/Near/Detail có méo), `view_street/roof/oblique/towers`.

## Camera mái (2026-12-22)
`view_roof` (bản cũ nhìn ngược lên từ vỉa hè, thấy toàn tường): nay chọn 2 lô nhà ống/cũ 3-5 tầng cạnh giữa phố, đặt camera ở tâm phố cao bằng mái + 1,6 m, nhìn ngang sang đường mái lô đối diện cách ~8 m, lens 55 → thấy gờ mái, máng, tôn quăn, sắt chờ, vệt rêu trong một khung (`bh5_<tag>_roof`, `_roof2`). Chạy riêng: `-- after roof` (~1,5 phút).
