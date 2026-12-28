# fetch_refs.py

Cập nhật: 2026-12-19

**Mục đích**: Tải ảnh Wikimedia Commons (thể loại Old Quarter, Streets in Hanoi, Tube houses... + tìm kiếm) về data/raw/facade_refs/NNN.jpg + refs.json (trang, tác giả, giấy phép, URL giấy phép). Lọc CC0/PD/CC BY/CC BY-SA, JPEG, rộng >= 2000. Cache danh sách ở _candidates.json. Gặp 429 thì lùi dần; chạy lại tiếp tục.

## Liên quan
pipeline/facade_atlas/README.md; docs/research/facade_atlas.md.

## Được dùng bởi
chạy tay (xem README thư mục).
