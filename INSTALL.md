# Cài đặt Hồ Gươm 3D

Cần: Windows 10/11, Python 3.10 trở lên, git + git-lfs, Chrome hoặc Edge.

**Chơi ngay**
1. `git lfs install` (một lần cho máy)
2. `git clone <địa chỉ repo>` rồi `cd ho-guom-3d`
3. `python setup/install.py` (kiểm tra file đủ, thiếu thì tự kéo bằng git lfs)
4. `python setup/play.py` (mở trình duyệt, không cần Node)

**Dựng lại asset (tùy chọn)**
- `python setup/install.py all` tải Blender 4.5.18 + BlenderGIS (khoảng 2 GB, vào thư mục `tools/`) và kiểm tra dữ liệu.
- Chạy lại lệnh đó là làm tiếp chỗ dở nếu đứt mạng.
- Chỉ xem tình trạng, không đổi gì: thêm `--check`.

Chi tiết, xử lý lỗi, giấy phép: [docs/INSTALL.md](docs/INSTALL.md)


Chỉ để chơi (tải ít hơn): `GIT_LFS_SKIP_SMUDGE=1 git clone https://github.com/dothai1990/phieu-du.git`, rồi `git lfs pull --include "web/**"`. Chi tiết: docs/INSTALL.md.


Nên dùng Git ≥ 2.45.2 (bản 2.45.1 chặn nhầm Git LFS khi clone — xem docs/INSTALL.md).
