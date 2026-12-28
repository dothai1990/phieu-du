# startscreen.css

Cập nhật: 2026-12-23 (D29)

Kiểu cho màn "Đi đâu?" (`#where`). Dùng biến màu của `style.css` (`--fg`, `--accent`).

## Bản đồ
- `#where`: nền gradient tối, cuộn dọc, lề 16 px (điện thoại không tràn ngang).
- `.wlist/.wcard/.wthumb/.wname/.wsub`: lưới thẻ nơi đã dựng (≥ 180 px, 2 cột khi ≤ 480 px).
- `.wsearch`: ô tìm + nút "Tìm".
- `.wopts/.wopt(.on)/.wtag`: danh sách ứng viên; `.west/.wline(.dim/.err)`: dòng ước tính, lỗi.
- `.wbar`, `.wsteps li.s-{pending,running,done,error}`: thanh + danh sách bước (chấm tròn, bước đang chạy nhấp nháy màu nhấn).

## Liên quan
- `web/src/startscreen.js`, `web/src/style.css` (`.screen`, `.seg`, `.bar`, `button.primary/link`).

## Được dùng bởi
- `web/index.html` (`<link>` sau `style.css`).

## 2026-12-24
Mục "Builder views": `.wwide` (màn tiến độ rộng 760 px), `.bbody` (bước + bản đồ ô cạnh nhau), `.bgrid`/`.blegend` + màu ô `i.t-wait|download|build|check|done|fail|shared` (dùng chung = sọc), `.blog` (Chi tiết), `.bsum` (tóm tắt), `.bjob`/`.bregion`/`.bacts` (trang Các vùng đã dựng), `.s-wait` (bước đang chờ máy), `button.primary.small`.
