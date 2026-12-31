# neartex_pack.py

Cập nhật: 2026-12-31

Tải ảnh ambientCG (CC0) và đóng gói lớp ảnh nhìn gần: gạch vỉa hè, đá kê, vân gỗ, nhựa đường vá, mặt nạ bẩn.

**Chưa được game dùng** (web/src chưa có `neartex.js`). Chạy tool sẽ ghi vào `web/assets/neartex/`; bản đã tạo đang để ở `data/work/t1231_neartex/neartex_assets/`. Khi đưa vào web/assets phải chạy lại manifest (xem HANDOFF "Quy tắc thường trực").

## Bản đồ
- `LAYERS` (thứ tự = chỉ số lớp): PavingStones112, 136, 111, 092, Granite005A, Planks023A, Road015C. `MASKS`: Leaking012C (R = vệt mưa), PaintedPlaster013 (G = mảng tróc), Leaking013C (B = đốm).
- Ra: `alb_<N>.jpg`, `nr_<N>.jpg` (chỉ 4 lớp gạch), `mask_<N>.jpg`, `meta.json`; N = 1024 và 512.
- Cache zip: `data/raw/textures/wd_<id>.zip`.

## Liên quan
walldetail_pack.py (cùng cách làm). Nguồn/giấy phép: docs/research/textures.md.
