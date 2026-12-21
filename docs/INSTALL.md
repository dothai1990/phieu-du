# INSTALL — cài đặt đầy đủ

## Yêu cầu
- Windows 10/11 (bước dựng asset dùng Blender bản Windows).
- Python 3.10+ (`python --version`), chỉ cần thư viện chuẩn.
- git và git-lfs (repo lưu file nhị phân bằng Git LFS).
- Chrome hoặc Edge có WebGL2.
- Chỉ để dựng lại asset: khoảng 2 GB trống cho `tools/` (Blender giải nén ~1 GB, file zip tải về bị xóa sau khi giải nén) và mạng ra internet.

## 1. Lấy mã nguồn
```
git lfs install
git clone <repo-private> ho-guom-3d
cd ho-guom-3d
```
Repo công khai: clone không cần đăng nhập. Nếu quên `git lfs install` trước khi clone, các file `.glb`, ảnh sẽ chỉ là file con trỏ vài chục byte; chạy `git lfs pull` (hoặc `python setup/install.py`, nó tự làm).

## 2. Chơi
```
python setup/install.py      # = "play": file LFS là file thật, kích thước khớp web/assets/manifest.json
python setup/play.py         # server 127.0.0.1, tự chọn cổng từ 8765, mở trình duyệt
```
`play.py` chỉ nghe 127.0.0.1. Thêm `--port N` hoặc `--no-open` nếu cần. Không cần Node.

## 3. Dựng lại asset
```
python setup/install.py pipeline   # Blender + BlenderGIS
python setup/install.py data       # kiểm tra data/raw so với setup/data_manifest.json
python setup/install.py all        # play + pipeline + data
```
- `--check`: chỉ báo cáo, không đổi gì. `--tools-dir D:\tools` hoặc biến `HOGUOM_TOOLS`: đổi nơi cài Blender (mặc định `tools/` trong repo, đã git-ignore).
- `pipeline`: tải Blender 4.5.18 LTS (zip ~400 MB, tải từng đoạn 32 MB, tiếp tục được), kiểm sha256 theo `setup/tools.lock.json`, giải nén, tạo thư mục `portable/`, cài BlenderGIS (commit cố định trong lock), bật add-on, thử import các module. Ghi đường dẫn vào `setup/local_paths.json` (git-ignore) để script đọc.
- `data`: `data/raw` đã nằm trong repo (LFS) nên dựng lại không cần mạng. Nếu thiếu file, lệnh báo script tải tương ứng; thêm `--fetch` để chạy luôn (`pipeline/fetch_osm.py` — không tham số = khôi phục ảnh chụp OSM nền `data/raw/osm/ha-noi/base_20261217/` + tile trong sổ `ledger.json`; tile mới theo vùng: `fetch_osm.py --region ha-noi --tiles missing`; `pipeline/fetch_textures.py`, `pipeline/landmarks/fetch_*.py`).
- Dựng: xem [BUILD.md](BUILD.md) (thay đường dẫn Blender bằng giá trị trong `setup/local_paths.json`, in ra bằng `python setup/blender_path.py`).
- Cập nhật manifest dữ liệu sau khi cố ý đổi `data/raw`: `python setup/make_data_manifest.py`.
- Ảnh gốc Wikimedia của atlas cửa (`data/raw/facade_refs/`) KHÔNG nằm trong git (chỉ `refs.json`). Chỉ cần khi cắt lại atlas: `python -I pipeline/facade_atlas/restore_refs.py` tải lại (chậm, lịch sự, chạy lại được) trước `rectify.py`/`pack_atlas.py`. Chạy web và dựng near không cần (Cập nhật: 2026-12-21).

## Xử lý lỗi
- **Proxy công ty cắt tải lớn**: script đã tải theo từng đoạn Range 32 MB và tự thử lại 5 lần; đứt thì chạy lại lệnh cũ, nó tiếp tục từ file `.part`. Kiểm tra TLS dùng kho chứng chỉ Windows, không bao giờ tắt kiểm tra.
- **`git lfs pull` lỗi / hết quota**: GitHub miễn phí cho 1 GB LFS lưu trữ và 1 GB băng thông mỗi tháng. Repo này khoảng 80 MB LFS nên mỗi lần clone tốn ~80 MB băng thông; nhiều máy clone liên tục sẽ chạm trần. Mua thêm data pack hoặc dùng tải về dạng zip từ máy đã có file.
- **Cổng bận**: `play.py` tự nhảy sang cổng kế tiếp và in địa chỉ thật. Dùng địa chỉ in ra.
- **Trang trắng / lỗi WebGL**: bật tăng tốc phần cứng trong Chrome/Edge; mở `chrome://gpu` kiểm tra WebGL2.
- **Chữ Việt lỗi khi chạy script OSM**: đặt `PYTHONUTF8=1`.
- **Blender báo thiếu BlenderGIS**: chạy lại `python setup/install.py pipeline`; xóa `tools/` rồi chạy lại nếu hỏng.

## Giấy phép và ghi nguồn
- Dữ liệu bản đồ: © OpenStreetMap contributors, giấy phép ODbL (nhà, đường, nước, cây).
- Cây (2026-12-18): vỏ cây ambientCG Bark001..012 (CC0) tải bằng `pipeline/treegen_fetch.py`, ảnh tham chiếu Wikimedia Commons (CC BY/BY-SA/CC0, ghi trong `data/raw/trees/refs/refs.json`) bằng `pipeline/treegen_refs.py`; cả hai nằm trong `data/raw` (LFS, nằm sẵn trong repo), không công cụ mới. Dựng lại cây: `python pipeline/build_trees.py --lib`.
- Texture: ambientCG, CC0. Nền cỏ cho web (`web/assets/ground/`, 2026-12-18: Grass004, Grass001, Grass003, Ground037) nằm sẵn trong repo (LFS); dựng lại bằng `python pipeline/fetch_textures.py` (cùng bước `data`, không công cụ mới).
- Mức Tối đa (D22, 2026-12-18): HDRI 4K (`web/assets/env/DaySkyHDRI063B_4K.exr`, cùng bầu trời với bản 2K) và bộ nền cỏ 2K (`web/assets/ground_hi/`) từ ambientCG, CC0; nằm sẵn trong repo (LFS), tùy chọn (thiếu thì game dùng bản thường). Dựng lại bằng `python pipeline/fetch_hires.py` (bản gốc lưu ở `data/raw/hires/`, thuộc bước `data`; không công cụ mới, chỉ cần Pillow như `fetch_textures.py`). `install.py play --check` chỉ ghi chú nếu thiếu.
- three.js (0.187.0) và three-mesh-bvh: MIT (kèm LICENSE trong `web/vendor/`).
- Blender (GPL) và BlenderGIS (GPL) chỉ là công cụ, repo không chứa; installer tải trực tiếp từ nguồn gốc.
- Ảnh Mapillary (CC BY-SA 4.0), nếu sau này dùng: phải ghi nguồn và giữ cùng giấy phép cho phần phái sinh.
- HDRI bầu trời `web/assets/env/`: ambientCG DaySkyHDRI063B (CC0), nguồn ghi trong `web/vendor/VERSIONS.md`.


## Chỉ cần chơi (tiết kiệm dung lượng)
Máy chỉ để chơi không cần dữ liệu gốc `data/raw` (ảnh tham chiếu, cache OSM, texture gốc — phần lớn dung lượng LFS):
```
GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/dothai1990/phieu-du.git
cd phieu-du
git lfs pull --include "web/**"
python setup/install.py
python setup/play.py
```
Khi cần dựng lại asset: `git lfs pull` (tải nốt phần còn lại) rồi `python setup/install.py all`.


## Lỗi "active post-checkout hook found during git clone"
Git 2.45.1 chặn nhầm hook của Git LFS khi clone (đã sửa ở Git 2.45.2). Cách xử lý: cập nhật Git (khuyên dùng), hoặc clone kèm biến `GIT_CLONE_PROTECTION_ACTIVE=false` (PowerShell: `$env:GIT_CLONE_PROTECTION_ACTIVE="false"` trước lệnh clone). Nếu đã lỡ clone lỗi: vào thư mục rồi chạy `git restore --source=HEAD :/` và `git lfs pull`.
