# Nhà phố cổ / Hồ Gươm: nghiên cứu kiểu nhà và cách dựng

Cập nhật: 2026-12-18. Dùng cho `pipeline/bldg.py`, `web/src/buildingmat.js`. Mục chưa kiểm chứng ghi `verify`.

## Nguồn
- Ảnh tham chiếu (Wikimedia Commons, tải bằng `pipeline/buildings_refs.py`, chỉ để nhìn, không chép điểm ảnh): `data/raw/buildings/refs/<nhóm>/<n>.jpg` + `refs.json` (URL, tác giả, giấy phép).
  - `oq_aerial/2.jpg`, `3.jpg` (CC BY 2.0, "Old Quarter rooftops, Hanoi (2)/(1)", Commons file 37781536514 / 26720993619): mái nhà phố cổ nhìn từ trên cao. `oq_aerial/1.jpg` = ảnh hàng không 1930 (PD), `4.jpg` = ô dù trên sân thượng (CC BY-SA 4.0).
  - `oq_street/1..4.jpg` (Hàng Bạc, ngã tư Hàng Bạc / Hàng Bồ; CC BY 2.0 / CC BY-SA 4.0): mặt phố nhà ống.
  - `french/2..4.jpg` (Lý Thái Tổ, CC BY-SA 4.0), `french/1.jpg` (Khai Trí Tiến Đức, CC BY-SA 3.0): biệt thự / nhà Pháp quanh hồ.
  - `modern/1.jpg` (khu tập thể 28B Điện Biên Phủ, CC BY-SA 4.0).
- OSM `data/raw/osm/buildings.json`: 7.514 nhà, `building=yes` 7.140; chỉ 239 có `building:levels`, 28 `height`, 29 `building:colour`, 112 `heritage`. Diện tích trung vị 44 m², tứ phân vị trên 101 m² (phần lớn khu bắc hồ đã vẽ từng nhà ống riêng; cạnh ngắn của hộp bao nhỏ nhất: trung vị 4,2 m ở phía bắc, 9,1 m ở phía nam).
- Quan sát các ảnh trên (đã xem trực tiếp):
  - Mái phố cổ: chủ yếu **tôn đỏ gạch / rỉ**, rồi **tôn xanh lá**, **ngói đất nung** nhà thấp cũ, sân thượng bê tông xám bẩn; bồn nước inox trụ ngang, bồn nhựa xanh, điều hòa, chậu cây, giàn phơi; nhà cao thấp xen kẽ từng nhà (bậc thang mái), tường hông xám loang ố.
  - Tường: xám bê tông bẩn, kem, vàng nhạt, trắng, vài nhà phấn (hồng, xanh lá, xanh dương); cửa sổ khung trắng hoặc nhôm, 1 đến 2 ô mỗi tầng, nhiều nhà gắn **chuồng cọp** sắt, ban công có lan can sắt.
  - Nhà Pháp: vàng kem / vàng đất, cửa sổ cao khung trắng, cửa chớp xanh lá, gờ phào ngang, trụ góc, mái ngói đất nung bốn mái, cổng rào trụ vuông (ảnh Lý Thái Tổ), phía sau là cao ốc kính xanh.

## Kiểu nhà (typology) và nơi đặt
| id | Kiểu | Đặt ở đâu (tọa độ cảnh, bắc = +y Blender) | Tầng | Mái |
|---|---|---|---|---|
| 0 | Nhà ống phố cổ | phía bắc hồ (y > 300) 78%; tây (x < -230) 52%; quanh hồ 35-45% | 2-7 (4 là mốc) | bằng 36%, tôn 36%, ngói 12%, vườn 16% |
| 1 | Nhà cũ 1-2 tầng mái ngói | rải đều, hay ở nhà nhỏ < 90 m², chùa/đền/nhà thờ theo thẻ | 1-2 | ngói 82%, tôn 18% |
| 2 | Nhà Pháp | phố Pháp (Tràng Tiền, Hàng Khay, Lý Thái Tổ, Ngô Quyền, Hàng Bài, Tràng Thi, Phan Chu Trinh, Lý Thường Kiệt, Trần Hưng Đạo, Quang Trung, Lê Thánh Tông... `verify` danh sách), nam hồ 40%, thẻ `heritage`/`start_date` < 1955, cơ quan/khách sạn ≤ 5 tầng | 2-4 (tầng cao 3,9-4,4 m) | ngói bốn mái 74% |
| 3 | Hiện đại | nhà lớn > 900 m², nhà có `levels` ≥ 9, văn phòng/khách sạn cao | 3-24 (OSM nếu có) | bằng + phòng thang máy |
| 4 | Khu tập thể | nhà ở/căn hộ > 300 m², đông và nam xa | 4-6 (5 là mốc) | tôn 52%, bằng 40% |
Biên giữa các vùng làm mờ bằng nhiễu giá trị (±70 m) và theo tên phố gần nhất nên ranh giới không thẳng. Thẻ OSM thắng luật vùng (`building=hotel/office/...`, `apartments`, `temple/church`, `building:colour`). Tỉ lệ chung và khoảng giá trị là ước lượng từ ảnh trên `verify` (chưa đếm có kiểm soát).

## Chia lô
- Hướng mặt tiền = cạnh dài nhất quay ra đường gần nhất (đường tới 22 m, nằm phía ngoài), nếu không có thì cạnh dài nhất. Cắt vuông góc với mặt tiền bằng đường thẳng cắt đa giác (cắt được đa giác lõm).
- Bề rộng lô: nhà ống 3,4-6 m (ngẫu nhiên 0,72-1,32 lần trung bình 4,6), nhà cũ ~5,2, nhà Pháp ~11, hiện đại ~26 (chỉ chia khi dài > 46 m), tập thể ~50 (chỉ chia khi > 95 m). Chiều sâu > 34 m (ống) / 46 m (loại khác) thì cắt đôi, hai dãy lưng nhau.
- Seed mỗi lô = id OSM × 131 + chỉ số lô × 7919 + 17: dựng lại luôn giống nhau.
- Tường chung hai nhà: chỉ vẽ phần nhà cao hơn nhô lên trên nhà thấp liền kề (so điểm cách tường 15 cm), nên mái giật cấp lộ tường hông ố bẩn và số tam giác giảm.
- Nhà thuộc "vùng chi tiết" (175 nhà mặt hồ) giữ nguyên bộ kit cũ, không chia.

## Cách vẽ mặt tiền (shader, không texture riêng)
Thuộc tính đỉnh: màu tường (COLOR_0), uv = mét, `_ba` = (seed, kiểu + 8 × loại tường, cao tầng), `_bl` = dài tường. Shader `web/src/buildingmat.js` tự vẽ: cửa sổ theo tầng và gian, khung, rèm / ánh đèn, cửa chớp, chuồng cọp, ban công, máy lạnh, cây, đồ phơi; tầng trệt nhà ống = cửa cuốn nhiều màu / cửa hàng mở + biển hiệu (chữ giả, không tên thật); nhà Pháp = cửa cao + chớp xanh + gờ + trụ; hiện đại = dải kính; mái tôn gợn sóng + rỉ; ngói; vườn sân thượng. Chi tiết xa tự tan thành màu trung bình theo kích thước điểm ảnh.
