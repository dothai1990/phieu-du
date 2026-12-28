# startscreen.js

Cập nhật: 2026-12-24 (nối CLI thật, trang "Các vùng đã dựng")

Màn "Bạn muốn đến đâu?" hiện trước khi nạp thế giới. Chọn nơi đã dựng → nạp ngay. Có server máy nhà (`web/serve.mjs` hoặc `setup/play.py`) thì thêm ô tìm → hỏi → dựng thật (`python -m pipeline.makeregion`) → màn tiến độ (tải lại trang vẫn bám lại việc đang chạy), và trang "Các vùng đã dựng". Host tĩnh / PWA: không có `/api` → chỉ hiện nơi đã dựng. Các màn vẽ ở `builder.js`.

## Bản đồ
- `skipStart(params)`: `?autostart`, `?selftest`, `?region=`, `?regionUrl=`, `?stream=0` → bỏ qua màn này.
- `wireWhereLink()`: `#btnWhere` "Đi nơi khác" và mọi nút `button[data-regions]` "Các vùng đã dựng" (chỉ `button`: thanh chọn vùng `<div class="seg" data-regions>` cùng thuộc tính, trước 2026-12-28 bị gắn nhầm click -> bấm nút vùng là rời trang, selftest stream không bao giờ xong) (menu bắt đầu + tạm dừng; chỉ hiện khi `GET api/regions` trả được) → tải lại trang bỏ `region/spawn/regionUrl/autostart`, nút vùng thêm `?manage=1`.
- `chooseStart(params)` → Promise `regionId | null`.
  - `loadRegions()`, nhóm theo frame/thành phố (`renderList`, `card`) như trước.
  - Tìm: `POST api/resolve {q}` (sai chính tả vẫn được). Hỏi (`ask`): nhiều nơi → "Bạn muốn đến nơi nào?" (nhãn "Đã dựng"/"Dựng dở"); nơi đã có → "Vào"; nơi dựng dở (`resume_region_id`) → không hỏi cỡ, nút "Dựng tiếp" (gửi `id`); nơi mới → "Bạn muốn dựng rộng chừng nào?" Nhỏ 0,4 / Vừa 0,8 / Lớn 1,2 km (lưới 2×2 / 4×4 / 6×6 ô). Ước tính: "N ô · còn M ô · khoảng X phút · Y MB", "Nối liền với <vùng>, dùng chung K ô", nguồn có (chỉ giá trị "yes"), "Chưa có công trình nổi bật.".
  - Dựng: `POST api/build` (409 → hiện việc đang chạy), `watch()` hỏi `GET api/build` mỗi 1,5 s → `drawProgress`. Dừng → `POST api/build/cancel`. Xong → "Vào chơi" nạp lại danh sách rồi vào `regionId`. Lỗi/dừng → "Thử lại"/"Dựng tiếp" gửi lại `job.request` (CLI làm tiếp từ marker).
  - `manage()` (`?manage=1` hoặc nút `#wManageLink`): `GET api/manage` → `drawManage`; dựng lại `POST api/rebuild`, xóa `POST api/delete`; lỗi hiện một dòng trên đầu.
  - Bám lại: lúc mở, có việc đang chạy hoặc việc đã xong mà `jobId` khác `localStorage phieudu.jobSeen` → màn tiến độ.
  - `?fakebuild=1` gửi `fake: true`; thêm `&fakefail=1` → việc giả dừng ở bước cửa hàng (thử màn lỗi).
- Lưu: `phieudu.region`, `phieudu.jobSeen`.

## Liên quan
`builder.js`, `startscreen.css`, `web/index.html` (`#where`, `#wManage`, `#wManageLink`, `[data-regions]`), `setup/regionapi.py` — qua: các điểm cuối `/api/*`. `main.js` gọi `skipStart`/`chooseStart`/`wireWhereLink`.
