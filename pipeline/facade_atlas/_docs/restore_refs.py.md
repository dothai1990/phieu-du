# restore_refs.py
Cập nhật: 2026-12-21

**Mục đích**: clone mới không có ảnh gốc Wikimedia (git-ignore, chỉ refs.json). Với mỗi ref thiếu file: tải `r["url"]` (thumb 2000 px), cách nhau >= 2,2 s, lùi 30*2^i s khi 429/503, UA riêng, ghi .tmp rồi os.replace. Chạy lại chỉ tải phần còn thiếu; thoát 1 nếu còn thiếu.

## Liên quan
refs.json; chạy trước rectify.py/pack_atlas.py. Được dùng bởi: docs/BUILD.md, docs/INSTALL.md.
