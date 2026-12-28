# make_data_manifest.py

Cập nhật: 2026-12-23

## Bản đồ
- Duyệt `data/raw`, bỏ `.blend .blend1 .part .log .done .tmp`; ghi `setup/data_manifest.json` (atomic).

## Liên quan
- `setup/install.py data` đọc file kết quả.

## Được dùng bởi
- Chạy tay sau khi cố ý đổi `data/raw`.


## Ghi chú 2026-12-21
- `LOCAL_ONLY_DIRS = ("facade_refs/",)`: ảnh gốc Wikimedia của atlas cửa chỉ để trên máy (anh duyệt, ~215 MB, không lên git); chỉ `refs.json` được ghi vào manifest và lên repo. Cần cắt lại atlas thì tải lại bằng `pipeline/facade_atlas/restore_refs.py` theo refs.json (các `fetch_*.py` bỏ qua ảnh đã có trong refs.json nên không dùng để khôi phục).

## Ghi chú 2026-12-23 (D30)
- `LOCAL_ONLY_DIRS` thêm `heights/google/` (ô Google 2.5D 1,6 GB + manifest) và `heights/gba/` (bản cắt GBA): chỉ trên máy, cũng có trong `.gitignore`. `data/raw/heights/<vùng>.json` (~420 KB) và `calib_*.json` vẫn lên manifest + git. Khôi phục cache: `python pipeline/heights_sidecar.py <vùng>` (chỉ cần khi dựng lại sidecar; dựng game không cần).
