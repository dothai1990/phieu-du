# iconic_points.py

Cập nhật: 2026-12-25 (vòng 3: 4 mục kiểm kê là điểm OSM)

Mô hình tay cho 4 mục kiểm kê mà OSM chỉ có ĐIỂM (node), không có chân nhà: `LyThaiToStatue`, `LeThaiToMonument`, `Nha48HangNgang`, `ChuaLyTrieu`. Chạy trong Blender; `iconic.py` gộp `BUILDERS` của file này vào danh sách của mình nên `build_iconic.py` / `build_landmarks.py` tự dựng.

## Bản đồ
- `FRONT`: hướng mặt chính (x Đông, y Bắc). Lý Thái Tổ quay về hồ (tây, `verify`), Lê Thái Tổ quay về hồ (đông, `verify`), chùa quay ra phố Lý Quốc Sư (tim đường cách điểm 11,8 m hướng ĐĐB, tính từ highways OSM).
- `SYNTH`: chân nhà giả (tọa độ thế giới) cho điểm không có way: Lê Thái Tổ = sân 7×7 m lệch 2 m về đông (tránh Đình Nam Hương w701882971); chùa = khung 11×15,3 m (cổng +6 m phía phố, sân, chính điện tới −8,5 m). `iconic.build_all` dùng khi `ring_of` rỗng.
- Hai điểm có way thành phố đang vẽ hộp → way đó vào kiểm kê (zone.py bỏ hộp) và làm chân nhà: bệ tượng `w704153598` (5,5 m vuông, cao 3,3), lô nhà ống `w1510707032` (~42×3,3 m).
- `mats(M)`: thêm đồng (`M_IcoBronze`, `M_IcoBronzeDark`, chỉ màu, không ảnh), dùng lại `M_IcoTileMoss`, `M_Paving`, `M_Dark` (không thêm texture mới).
- `frame(c, n)`: ma trận khung cục bộ (x dọc mặt chính, +y = hướng mặt, z lên). `limb()`: trụ/nón giữa 2 điểm (tay, ống tay áo, cuộn chiếu).
- `figure(B, m, Mx, z0, h, pose)`: tượng người đứng mặc áo bào (8 đầu). `scroll` = tay phải giơ, tay trái ôm cuộn chiếu, mũ bình thiên (ảnh Lý Thái Tổ); `sword` = hai tay chống kiếm, mũ cánh (Lê Thái Tổ, `verify`).
- `balustrade()`: lan can đá thấp quanh sân vuông, chừa lối giữa mặt trước.
- `ly_thai_to`: sân 12 m + lan can trắng, đế 3 bậc theo chân way, khối đồng sẫm 2,1 m, gờ, tấm biển trơn (D25), tượng 6,4 m → tổng ~10,3 m (OSM height 10.1).
- `le_thai_to`: sân cao 0,9 m + 3 bậc phía hồ, bệ đá sáng 3 tầng, tượng 3,4 m (không có ảnh tự do: mọi số đo `verify`).
- `nha_48_hang_ngang`: theo hộp định hướng của lô; mặt chính = đầu lô gần điểm OSM (phố Hàng Ngang). Nhà trước 2 tầng / sân / nhà giữa / sân / nhà sau, mái ngói dốc ra phố; mặt tiền: cửa ván, cột, gờ, ban công lan can sắt, 2 cửa sổ chớp xanh, gờ đỉnh, tường chắn mái (`verify`, không có ảnh).
- `chua_ly_trieu`: tam quan vàng (cửa vòm tối, tầng trên + biển trơn, 2 lớp mái cong), 4 trụ biểu đầu búp sen, tường phố mũ ngói, sân lát + lư đồng, chính điện 9×8 m cửa sơn son, 4 cột đỏ, mái cong ngói rêu, bờ nóc + đầu đao.

## Liên quan
- `iconic.py` (K, mats, `build_all` truyền `k.pt` = điểm OSM tọa độ cục bộ), `bl_common.py` (Builder), `geom2d.obb`.
- Ảnh: `data/raw/landmarks/refs/iconic/LyThaiToStatue*.jpg`, `ChuaLyTrieu*.jpg` + `refs.json`; nghiên cứu `docs/research/landmarks.md` mục "Vòng 3".

## Được dùng bởi
- `iconic.py` (`BUILDERS.update(IP.BUILDERS)`, `IP.SYNTH`), `build_iconic.py` (FRONT/CLOSE cho ảnh kiểm).
