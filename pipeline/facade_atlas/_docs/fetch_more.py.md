# fetch_more.py
Cập nhật: 2026-12-21
Tải vòng 2 ảnh Commons (thể loại phố cổ + tìm kiếm), ≥2,2 s/yêu cầu, lùi 30·2^i s khi 429/503, cache _cand2.json, nối tiếp refs.json. Chạy: `python -I pipeline/facade_atlas/fetch_more.py [số ảnh mới tối đa]`. Giấy phép lọc CC0/PD/CC BY/CC BY-SA.

**2026-12-21 (sửa review Opus)**: ghi refs.json/_cand2.json bằng tmp + os.replace, ảnh ghi nguyên tử; thẻ chỉ đánh dấu xong khi liệt kê thành công (`listing` trả None nếu lỗi). Tải lại ảnh còn thiếu trên clone mới: `restore_refs.py`. Cập nhật: 2026-12-21
