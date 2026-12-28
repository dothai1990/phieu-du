# photomatch_refs.py

Tìm ảnh Wikimedia Commons có tọa độ trong vùng game, làm bảng ảnh nhỏ để chọn, tải ảnh đã chọn về `data/raw/photo_refs/` (chỉ để máy) kèm `refs.json`.

## Bản đồ
- `search <workdir>` — `list=geosearch` quanh 4 tâm (hồ, phố cổ, Tràng Tiền, phố cổ tây), bỏ tên kiểu đêm/nội thất/món ăn, lấy `imageinfo` (giấy phép, tác giả, ngày) + wikitext để đọc `heading:` trong `{{Location}}`. Chỉ giữ giấy phép tự do (CC0 / PD / CC BY / CC BY-SA), ảnh ngang ≥ 1000 px. Ghi `cands.json`; bảng ảnh `sheet_*.jpg` chỉ cho ảnh có hướng + tên phố/hồ.
- `fetch <workdir> <n,n,..>` — tải bản 1280 px (Commons chỉ cho cỡ chuẩn), ghi `refs.json`: file, title, author, licence, url, date, lat, lon, heading_deg, scene_x/z (cùng công thức pipeline/geo.py). Giữ các trường `cam_*`, `spot`, `note` đã chỉnh tay.
- `fetch_bytes` — chờ và thử lại khi Commons trả 429; `api` lưu đệm JSON trong workdir.

## Liên quan
- `pipeline/geo.py` (hợp đồng tọa độ), `grade_refs.py` (bản cũ chỉ lấy màu, không vị trí).

## Được dùng bởi
- Chạy tay; kết quả đọc bởi `photomatch_compose.py`.

## Ghi chú
- Mạng lịch sự: tuần tự, nghỉ 1,5 s, User-Agent chung. Không dùng Google Street View.
