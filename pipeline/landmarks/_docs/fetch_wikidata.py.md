# fetch_wikidata.py

Cập nhật: 2026-12-24

Lấy năm xây (P571) và phong cách kiến trúc (P149, nhãn tiếng Anh) của các nhà trong kiểm kê có QID → `data/raw/landmarks/<vùng>/wikidata_era.json`.

## Chạy
`python pipeline/landmarks/fetch_wikidata.py [vùng]` (mặc định `ha-noi`; Python thường). Có cache: chạy lại không gọi mạng cho QID đã có. 1 lệnh `wbgetentities`/50 QID + 1 lệnh nhãn; User-Agent chung, lùi lại khi 429, ghi file nguyên tử.

## Lưu ý
- KHÔNG dùng `wikidata.json` (file đó là cache số sitelink của `inventory.py`).
- P571 đôi khi là năm thành lập cơ quan chứ không phải năm xây (VOV = 1945) → `procedural.HINTS` ghi đè.

## Được dùng bởi
- `procedural.family_of` (đọc `wikidata_era.json` nếu có).
