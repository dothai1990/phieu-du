# fetch_hires.py

Cập nhật: 2026-12-19

**Mục đích:** Tải asset độ nét cao cho mức "Tối đa" (SPEC D22), toàn bộ CC0 từ ambientCG, cùng chất liệu/bầu trời với bộ thường: HDRI 4K `web/assets/env/DaySkyHDRI063B_4K.exr`, bộ nền 2K `web/assets/ground_hi/` (grass_a, grass_b, grass_dry, dirt, grass_a_nor).

**Lưu ý:** Cache gốc ở `data/raw/hires/`; chạy lại là bỏ qua khi đã có. Cần Pillow để nén lại JPG nền. Dùng: `python pipeline/fetch_hires.py`.

## Bản đồ
- Tải zip ambientCG → lấy file → nén/đổi tên → ghi nguyên tử.

## Liên quan
- `setup/install.py` (bước data, FETCHERS), `web/src/stage.js`/`groundmat.js` (nạp *_hi ở Tối đa)

## Được dùng bởi
- Bộ cài khi thiếu dữ liệu `hires/`

- 2026-12-24 NẮNG SÁNG: trời DaySkyHDRI067B (ambientCG CC0, 2K 3,7 MB / 4K 13,7 MB; mặt trời đo 39,34°, lệch tâm 0,01°), nắng sunAzimuthDeg 110 / sunElevationDeg 39.3 (9 giờ sáng ngày xuân phân ở Hà Nội), sunColor 0xffe2bc. Cân sáng để bóng cây/nhà tối rõ (~2,5 lần): envIntensity 2.0→1.1, hemi 0.25→0.12, gi.js gik 1.6→1.0, fogColor 0xa3b1bd. Đo trời: `node data/work/rebuild_1224/exr_sun.mjs <exr>`; khảo sát 144 trời: data/work/rebuild_1224/hdri_survey.py + hdri_fetch.py. Bản cũ config: data/work/rebuild_1224/config.before_sun.js. Ảnh kiểm bóng: web/_shots/sun_1224/cmp.jpg.
