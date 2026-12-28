# pipeline/regionsetup/tests/

Cập nhật: 2026-12-23

Kiểm bộ D29 resolver bằng cassette `data/raw/geocode_cache/` (offline, tất định — chạy được trong CI không mạng).

| File | Vai trò |
|---|---|
| `test_resolver.py` | 30 truy vấn (18 vòng 2 + 12 mới), đúng = ứng viên nằm trong bán kính quanh điểm mong đợi; tỉ lệ top-1/top-5; fold/variants; "tây hồ" mơ hồ; schema đề xuất ([_docs/test_resolver.py.md](_docs/test_resolver.py.md)) |

## Liên kết
Kiểm `../geocode.py`, `../propose.py`, `../coverage.py` qua `../net.py`. Thêm truy vấn → chạy `--record` (online) một lần để ghi cassette, rồi mới chạy unittest.
