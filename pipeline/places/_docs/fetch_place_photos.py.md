# fetch_place_photos.py (2026-12-28)

Bước "Tên địa điểm + ảnh thật" của skill `dung-dia-danh`: ảnh thật Wikimedia Commons cho từng địa điểm, ghi `places.json` cho game (`web/src/places.js`, `gallery.js`).

## Chạy
```
python pipeline/places/fetch_place_photos.py --region ha-noi [--list <places_list.json>] [--out web/assets/places] [--only id,id] [--refresh id,id]
```
- Vào: `data/raw/landmarks/<vùng>/places_list.json` (`places`: `id`, `node` (mục trong `inventory.json`, lấy x/z/radius/tên OSM), `name` (tên hiển thị tiếng Việt; bỏ trống = nhãn vi Wikidata, rồi tên OSM), `wikidata`, `commons` (tên category Commons gợi ý), `search` (từ khoá tìm category khi không có, phải kiểm bằng mắt), `x`,`z`,`r0` (khi không có trong inventory), `exterior` (ép tên File)).
- Ra: `<out>/<id>/NN.webp` (≤ 1280 px, ~100–170 KB, `01` = ảnh ngoài, còn lại ảnh trong) và `<out>/places.json`.
- Vùng khác Hà Nội: đặt `--out web/assets/places/<vùng>` (game thử `places/<vùng>/places.json` trước).
- Chạy lại được, tiếp tục được: câu trả lời API cache ở `data/work/places_1228/cache/api`, kết quả chọn ở `cache/place_<id>.json`, `.webp` có rồi thì bỏ qua. Kết quả không có ảnh được thử lại mỗi lần chạy. `--refresh id` chọn lại hẳn.
- Một luồng, nghỉ 1,2 s giữa các lần gọi mạng, backoff dài khi 429, User-Agent `phieu-du-client/1.0`, TLS bật (dùng Python urllib, không dùng curl.exe).

## Cách chọn ảnh
- Nguồn ứng viên: Wikidata (P18, P373) + category gợi ý + category con "interior/nội thất/..." (sâu 2 cấp, ≤ 120 file mỗi cấp).
- Chỉ giấy phép CC0 / CC BY / CC BY-SA (không NC/ND, không phạm vi công cộng); tác giả + giấy phép + liên kết lấy từ `extmetadata`.
- Ảnh ngoài (đúng 1): điểm theo ảnh liền kề P18 (+3), nằm trong category chính (+1), ngang 1,2–2 (+2), rộng ≥ 1000 px, năm chụp (≥ 2018 +3), trừ điểm tên/category có đêm, lễ hội, đèn lồng, bay trên cao, chi tiết, bản vẽ, ảnh cũ...; ảnh tải về mà sáng trung bình < 85 (ban đêm) bị loại. Danh sách xếp hạng nằm ở `cache/place_<id>.json` (`ext_ranked`).
- Ảnh trong: file trong category con nội thất hoặc tên có từ nội thất, ≤ 9 ảnh, mỗi kiểu tên một ảnh, loại ảnh quá tối.
- `cam` của ảnh ngoài: toạ độ máy ảnh `{lat, lon, heading, kind}` đọc từ mẫu `{{Location}}` / `{{Object location}}` trên trang file (`kind` = camera|object|file), hướng nếu có; không có thì `null`.

## Bản đồ
`Api.get` (cache) · `http` (retry) · `wikidata_info` · `cat_members` · `collect` · `info` · `prep` · `score_ext` / `score_int` · `process` · `main` (ghi `places.json`).

## Được dùng bởi
Skill `dung-dia-danh` (bước ảnh). Đầu ra đọc bởi `web/src/places.js`. Không nằm trong `GEN_FILES`.

2026-12-30: (1) khóa `"manual": [mục ảnh]` trong places_list cho ảnh thêm tay (giấy phép script không nhận, vd. phạm vi công cộng: Hilton Opera, script `data/work/lm_1230/add_hilton.py`); nơi có `manual` không bao giờ bị chọn lại hay xóa. (2) `--refresh` giữ ảnh cũ ở `<id>.old` tới khi bản ghi mới xong, lỗi thì trả lại (`data/work/lm_1230/test_refresh.py`).
