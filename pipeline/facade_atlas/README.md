# pipeline/facade_atlas

Cập nhật: 2026-12-21

Tạo atlas ảnh thật cửa sổ/cửa đi/cửa hàng/ban công cho `web/assets/facade_atlas/` (D24 bước A). Chỉ Python (PIL + numpy), không GPU. Chạy bằng `python -I`.

| File | Việc |
|---|---|
| restore_refs.py | CLONE MỚI: tải lại ảnh còn thiếu theo `url` trong refs.json (≥2,2 s/yêu cầu, lùi khi 429, ghi nguyên tử); chạy TRƯỚC rectify/pack_atlas: `python -I pipeline/facade_atlas/restore_refs.py` |
| fetch_refs.py | tải ảnh Commons (giấy phép lọc sẵn) -> data/raw/facade_refs/ + refs.json |
| review.py | tờ ảnh `sheets`, ảnh có lưới `grid NNN`, kiểm khung `quads` -> data/work/facade_atlas/review/ |
| make_elements.py (+ elements_more.py) | bảng chọn tay các ô -> elements.json |
| rectify.py | nắn thẳng từng ô -> data/work/facade_atlas/cells/ |
| swatches.py | bảng mảnh "da" vật liệu (sơn, chớp, sắt, vữa, nội thất) cắt từ ô đã nắn |
| pack_atlas.py | cân màu, xếp atlas, meta.json, normal, tờ xem trước data/preview/facade_atlas_sheet.png |

## Liên kết
fetch_refs -> refs.json -> review (chọn tay) -> make_elements -> elements.json -> rectify -> pack_atlas -> web/assets/facade_atlas/. Nghiên cứu/giấy phép: docs/research/facade_atlas.md. Người dùng tiếp theo: shader nhà (web/src/buildingmat.js) và cửa lõm gần camera (pipeline, D24 bước B/C).

**v2 (2026-12-18, cửa 3D thật)**: ô cắt sát lỗ cửa, thêm `albedo_delit.jpg` (+2k, khử bóng nắng) và `meta.json["swatches"]`; chạy `python -I pipeline/facade_atlas/pack_atlas.py` (~2 phút, 1 luồng). Ngoài repo: pipeline/winunit.py dùng swatches theo id.

**Vòng 2 (Cập nhật: 2026-12-21)**: `fetch_more.py` (tải thêm, ≥2,2 s/yêu cầu, lùi dần khi 429, tiếp tục từ refs.json) + hàng mới trong `elements_more.py` (ảnh 060-072, bảng CITY) -> 99 ô (trước 51): window_tube 24, window_french 24, window_modern 8, door 19, shopfront 15 (2 loại vì chữ: sf014, sf018), balcony 9. `meta.json` mỗi ô có `city`. Atlas 12,3 MB (JPEG q82). Ô cũ giữ id; vị trí uv đổi (meta đọc lúc chạy). Nguồn mới: Ji-Elle (CC BY-SA 4.0, Hà Nội) + Hội An (CC BY 4.0).

**Khôi phục ảnh gốc (2026-12-21)**: ảnh Wikimedia nằm ngoài git (chỉ `refs.json`). `fetch_refs.py`/`fetch_more.py` bỏ qua tên đã có trong refs.json nên không tải lại được; sau khi clone, chạy `python -I pipeline/facade_atlas/restore_refs.py` (tiếp tục được, chạy lại chỉ tải phần còn thiếu) rồi mới `rectify.py` / `pack_atlas.py`. `meta.json["exclude"]` = các ô có chữ đọc được (winunit.py và web đọc từ đó).
