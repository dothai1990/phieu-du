# Atlas cửa thật từ ảnh (D24 bước A)

Cập nhật: 2026-12-18

## Kết quả
- `web/assets/facade_atlas/`: `albedo.jpg` 4096² (4,4 MB), `albedo_2k.jpg` (1,0 MB), `normal.jpg` 2048² (0,4 MB), `meta.json`. Tổng ~5,8 MB. Ảnh xem nhanh: `data/preview/facade_atlas_sheet.png`.
- 51 ô: window_tube 14, window_french 13, door 14, shopfront 9, balcony 1; **window_modern 0**. THIẾU so mục tiêu: window_tube 24, window_french 12 (đủ), window_modern 8, door 10 (đủ), shopfront 16, balcony 10.
- Lý do thiếu: Wikimedia chặn tải (HTTP 429) giữa chừng nên chỉ có 55 ảnh gốc (mục tiêu 60-150), phần lớn không dùng được (ảnh tháp nước, nội thất, đồ vật). Ảnh dùng được tập trung ở loạt nhà phố Nam Định (Hồng Phong, Hải Bà Trưng, Hàng Đồng, Hàng Cấp...) + trụ sở kiểu Pháp ở Hà Nội (ảnh 002, 004). Nhà phố Nam Định có hình thức giống nhà ống/nhà Pháp phố cổ; ghi rõ để khỏi nhầm là toàn Hà Nội.

## Nguồn và giấy phép
Ảnh Wikimedia Commons, chỉ CC0/PD/CC BY/CC BY-SA (lọc trong `fetch_refs.py`); thông tin từng ảnh trong `data/raw/facade_refs/refs.json` (trang, tác giả, giấy phép). Giấy phép các ảnh đã dùng: CC BY 2.0, CC BY-SA 4.0. Vì có ảnh CC BY-SA, atlas là tác phẩm phái sinh: **phát hành theo CC BY-SA 4.0**, kèm danh sách tác giả (`meta.json` mục `attribution`; chép sang "Nguồn dữ liệu" của game).
Tác giả đã dùng:
- I Love Triệu Đà (CC BY-SA 4.0)
- Phương Huy (CC BY-SA 4.0)
- Richard Mortel from Riyadh, Saudi Arabia (CC BY 2.0)
- The Hanoian (CC BY-SA 4.0)

## Cách làm
1. `fetch_refs.py`: API Commons (thể loại + tìm kiếm), tải ảnh thumb, ≤1 yêu cầu/giây (nghỉ 2-7 s), TLS bình thường, User-Agent riêng. Chạy lại tiếp tục từ chỗ dừng.
2. Xem ảnh bằng `review.py sheets|grid <số ảnh>` (lưới tọa độ trên ảnh 1500 px rộng), chọn tay khung từng ô (hình chữ nhật hoặc 4 góc) trong `make_elements.py` + `elements_more.py` -> `elements.json`.
3. `rectify.py`: giải ma trận đồng nhất 3x3 từ 4 góc (numpy), nắn thẳng bằng `Image.transform(PERSPECTIVE, BICUBIC)`, giữ ~4% tường quanh ô, làm mờ vùng `blur` nếu có.
4. `pack_atlas.py`: cân trắng nhẹ theo ảnh (60%), khớp độ sáng, làm nét nhẹ, xếp kệ vào 4096² (viền 8 px nhân bản mép), sinh `albedo_2k`, `normal` (độ cao từ độ sáng, vùng `glass_rect` lõm), `meta.json`, tờ xem trước.
Bóng đổ mạnh của ảnh gốc GIỮ NGUYÊN (chưa gỡ). Một số ô có dây điện / vệt tối chéo (wt014b, wf019a/b, sf017/sf018 hơi nghiêng); ô có mặt người hoặc đèn cầu/cột che đã loại (wf004b, wf002f/g/j). Biển hiệu thật: chỉ lấy phần cửa không có chữ; không có biển số, mặt người.

## meta.json
`{version,size:4096,origin:"top-left",normal:{file,size:2048},files,licence,cells:[{id,type,u0,v0,u1,v1,aspect,ref,lit,glass_rect?}],attribution:[{ref,file,title,page,author,licence,licence_url}]}`. u,v theo gốc trên-trái (flipY=false, hoặc v'=1-v); `ref` = chỉ số trong refs.json; `glass_rect` = [x0,y0,x1,y1] phần ô (0..1 trong ô) là phần mở/kính. Chỉ vài ô có `glass_rect`; `lit` đều false.

## Còn lại (cho phiên sau)
Cần thêm ảnh (chờ hết 429, chạy lại `fetch_refs.py`; thêm từ khóa "Hàng Bông", "phố Tạ Hiện", ảnh ban công/cửa kính nhôm/cửa hàng), rồi chọn thêm ô bằng `review.py` và thêm hàng vào `elements_more.py` -> `make_elements.py` -> `rectify.py` -> `pack_atlas.py`. `install.py` play-check chưa biết file atlas mới (chỉ ghi chú, chưa sửa manifest).

## Vòng 2 (Cập nhật: 2026-12-21)
- 99 ô: window_tube 24, window_french 24, window_modern 8, door 19, shopfront 15 (2 loại vì chữ), balcony 9 (trước: 14/13/0/14/9/1). Atlas 12,3 MB.
- Ảnh mới 056-075 (Wikimedia, CC BY-SA 4.0 / CC BY 4.0 / CC0): loạt "Immeuble à Hanoi" của Ji-Elle (060-065: cửa nhôm kính, ban công sắt, cửa gỗ kính Pháp; Hà Nội, khu Hoàn Kiếm/Bát Sứ) và Hội An Shophouse (066-072: chớp gỗ, song sắt, cửa hàng; Hội An, chọn làm "Việt Nam thứ hai"). 073-075 tải nhầm (không dùng). Mỗi ô ghi `city` trong meta.
- Chưa có ảnh Hàng Bông/Tạ Hiện/Hàng Bạc/Hàng Gai riêng: Wikimedia vẫn chặn 429 nhiều, tìm theo thể loại các phố này trả 0 ảnh. Shopfront thiếu 2 so với +8.
- Cửa nhôm kính chụp từ dưới lên: đã nắn bằng hình thang cho vài ô, còn hơi nghiêng (wm060a/b/d, wm062d). Ô nghiêng nặng/có dây điện đã bỏ. Mặt người: không có; người ngồi trong quán (sf072a/b, wt072a-c) và biển "Bảo tàng" (d067) đã làm mờ; ô sf069a/b có tranh dân gian vẽ (không phải mặt thật); sf068a có ma-nơ-canh.
