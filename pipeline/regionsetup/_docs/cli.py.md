# cli.py

Cập nhật: 2026-12-23

**Mục đích**: dòng lệnh D29 `python -m pipeline.regionsetup "<tên>"` (`__main__.py` chỉ gọi `main()`).

**Vào/ra**: tham số `name`, `--country`, `--limit 5`, `--pick N` (1-based), `--offline`, `--no-coverage`, `--json`, `--out <file>`. In: danh sách ứng viên (`*` = ứng viên được đề xuất, loại, toạ độ, điểm, bước tìm ra), dòng đề xuất (id, tên, gốc, khung km, số tile, style), số đếm OSM, nguồn có/không, thứ tự chiều cao, cờ + ghi chú. stderr: số lần trúng cache / số yêu cầu mạng. Mã thoát 0 / 2 (không thấy hoặc `--pick` sai) / 3 (mơ hồ, chưa `--pick`).

**Lưu ý**: `--json` + `--out` gồm thêm `ambiguous`, `confidence`. Chạy từ gốc repo.

## Liên quan
`geocode.py`, `propose.py`, `net.py`

## Được dùng bởi
người dùng / phiên chính (chưa có script nào gọi)
