# install.py

Cập nhật: 2026-12-19

## Bản đồ
- `step_play`: tìm file con trỏ LFS trong `web/assets`, `data/raw` → `git lfs pull`; so size với `web/assets/manifest.json`.
- `fetch_chunked`: tải Range 32 MB, kiểm 206 + Content-Range, `.part` rồi `os.replace` + `.done`.
- `step_pipeline` → `install_blender` (zip, sha256, giải nén vào `_extract_blender` rồi đổi tên), `install_bgis` (codeload theo commit, chép vào `portable/scripts/addons/BlenderGIS`), bật add-on lần đầu, kiểm import bằng `--python-expr`, ghi `local_paths.json`.
- `step_data`: so sha256/size với `data_manifest.json`; `FETCHERS` ánh xạ thư mục → script tải.
- Lần tải đầu mà lock thiếu sha256/size thì ghi lại vào `tools.lock.json`.

## Liên quan
- `setup/tools.lock.json`, `setup/data_manifest.json`, `web/assets/manifest.json`
- `pipeline/fetch_osm.py`, `pipeline/fetch_textures.py`, `pipeline/landmarks/fetch_osm.py`, `pipeline/landmarks/fetch_textures.py` — qua: `--fetch`
- `pipeline/fetch_chunked.py` — logic chép

## Được dùng bởi
- Người dùng (INSTALL.md). Mã thoát 1 nếu có vấn đề.

**2026-12-21 (D18 S1)**: `step_play` còn kiểm manifest v2: mỗi `regions[].file` → `region.json` → tồn tại + bytes từng file tile/feature, và `shared.materials`. sha256 từng file: `python pipeline/check_tiles.py`. Manifest v1 (không có `regions`) vẫn chạy. Cập nhật: 2026-12-21

- 2026-12-24 NẮNG SÁNG: trời DaySkyHDRI067B (ambientCG CC0, 2K 3,7 MB / 4K 13,7 MB; mặt trời đo 39,34°, lệch tâm 0,01°), nắng sunAzimuthDeg 110 / sunElevationDeg 39.3 (9 giờ sáng ngày xuân phân ở Hà Nội), sunColor 0xffe2bc. Cân sáng để bóng cây/nhà tối rõ (~2,5 lần): envIntensity 2.0→1.1, hemi 0.25→0.12, gi.js gik 1.6→1.0, fogColor 0xa3b1bd. Đo trời: `node data/work/rebuild_1224/exr_sun.mjs <exr>`; khảo sát 144 trời: data/work/rebuild_1224/hdri_survey.py + hdri_fetch.py. Bản cũ config: data/work/rebuild_1224/config.before_sun.js. Ảnh kiểm bóng: web/_shots/sun_1224/cmp.jpg.
