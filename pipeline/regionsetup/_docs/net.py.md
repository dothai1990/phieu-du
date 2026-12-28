# net.py

Cập nhật: 2026-12-23

**Mục đích**: lớp mạng + cassette cho regionsetup: mọi phản hồi lưu đĩa, chạy lại không gọi mạng, test phát lại offline.

**Vào/ra**: `fetch_json(source, key, url, trim=None, data=None, timeout=40)` → `{"status": 200|mã lỗi|"offline-miss"|"bad-json", "body": …}`. `set_offline(flag)`, `is_offline()`, `stats{hit, miss, net}`, `CACHE_DIR` = `data/raw/geocode_cache/`, `UA`.

**Logic / vì sao**: cache = 1 file JSON/nguồn (`nominatim.json`, `wikipedia.json`, `overpass.json`), khoá = chuỗi yêu cầu chuẩn hoá; `trim()` chỉ giữ trường cần dùng (file nhỏ, commit được); ghi nguyên tử (`.part` → `os.replace`, an toàn khi mất điện); `sort_keys` để diff git ổn định. Chỉ lưu 200 — lỗi không lưu để lần sau thử lại. Giãn cách theo host: Nominatim 1,1 s (chính sách ≤ 1 req/s), Wikipedia 0,5 s, Overpass 3 s; 429/502/503/504 lùi lại (tôn trọng `Retry-After`). TLS luôn kiểm (`ssl.create_default_context()`, kho chứng chỉ Windows). UA không có thông tin cá nhân. Offline: env `REGIONSETUP_OFFLINE=1` hoặc `set_offline(True)`.

**Lưu ý**: không gọi song song (giãn cách theo tiến trình). Không dùng cho tải file lớn (dùng `pipeline/fetch_chunked.py`).

## Liên quan
`data/raw/geocode_cache/`

## Được dùng bởi
`geocode.py`, `coverage.py`, `cli.py` (`set_offline`, `stats`), `tests/test_resolver.py`

**Cập nhật: 2026-12-23 (sửa theo Opus review)**: `fetch_json`: `trim` trả None → không cache, trả status `bad-body` (để thử mirror kế).
