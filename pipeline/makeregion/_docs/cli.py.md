# cli.py

Cập nhật: 2026-12-23

**Mục đích**: điểm vào `python -m pipeline.makeregion`: đọc tham số, chọn chế độ, tìm nơi, dựng `Ctx`, in kế hoạch, hỏi xác nhận, gọi `steps.execute`, đổi lỗi thành mã thoát + `error_vi`.

**Bản đồ**: `_args` (thêm `--name` → `a.label`, gộp vào `a.name`), `resolve_json(name)` (ứng viên + `existing_region_id` + `joins_region_id`, lưu ứng viên vào `data/raw/geocode_cache/makeregion_picks.json`), `_candidate(a, P)` (pick-lat/lon → cache picks → resolve gần nhất ≤ 150 m → điểm trần; hoặc tên → danh sách, trùng tên → hỏi/`--pick`/thoát 3), `build_ctx(a, P)` (id có sẵn → dùng lại; trùng vùng có sẵn → "đã có"; `make_config`; mọi tile đã có ở vùng cùng frame → dùng lại vùng đó), `main()`.

**Logic / vì sao**:
- `--dry-run` và `--estimate-json` không tạo file tiến độ, không ghi log, không ghi config; `--resolve-json` chỉ ghi cache.
- Vùng mới chỉ dựng khi `--yes` hoặc trả lời y ở terminal (không có terminal → thoát 5).
- Hủy (`Cancelled`) → state "cancelled", xóa file `.cancel`, thoát 4. `StepError` → `error_vi` của bước. Lỗi khác → traceback vào run.log.

## Liên quan
`steps.py`, `regioncfg.py`, `core.py` (`Progress`), `pipeline/regionsetup/geocode.py` (`resolve`), README mục "Hợp đồng tiến độ".

## Giao diện dựng vùng (2026-12-24)
Thêm `--regions-json`, `--delete-region ID [--confirm-home]` (→ `manage.py`). `_candidate`: có `--id` của vùng đã có config + `--pick-lat/lon` → ứng viên tổng hợp, không gọi geocode (nút "Dựng lại phần cũ").
