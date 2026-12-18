# Cầu Thê Húc + Đắc Nguyệt Lâu + cổng đầu cầu phía bờ — tham chiếu ảnh thật

Cập nhật: 2026-12-18. Dùng cho `pipeline/landmarks/thehuc.py` (+ `thehuc_tex.py`). Số chưa kiểm ghi `verify`.

## Nguồn ảnh (đã cache)
- 26 ảnh từ Wikimedia Commons (thư mục "Category:Thê Húc Bridge" và "Category:Ngọc Sơn Temple"), bản 1600 px, ở `data/raw/landmarks/refs/thehuc/`; `refs.json` ghi file, trang Commons, tác giả, giấy phép, ảnh cho thấy gì. Lấy bằng API `generator=categorymembers` + `imageinfo` (Python urllib + ssl mặc định, có User-Agent, nghỉ giữa các lần gọi vì bị 429). Giấy phép: CC0, CC BY 2.0/4.0, CC BY-SA 2.0/3.0/4.0, Public domain (2 ảnh cũ 1884 và bưu thiếp đầu thế kỷ 20).
- **Không dùng điểm ảnh của ảnh nào làm texture**: texture vẽ thủ tục bằng numpy (`thehuc_tex.py`), màu lấy mẫu từ ảnh → không cần ghi công ảnh trong game; tác giả vẫn liệt kê trong `refs.json`.
- Ảnh chính: `On_Th_H_c_Bridge_25-12-2016.jpg` (cạnh cầu: cột, xà, lan can, bảng chữ vàng), `Ngoc_Son_Temple_on_Hoan_Kiem_Lake_9753135371_.jpg` (CC0, nhìn dọc mặt cầu tới cổng), `Musical_group_on_The_Huc_Bridge...jpg` (bề rộng, lan can), `C_ng_n_Ng_c_S_n.jpg` (Đắc Nguyệt Lâu chính diện), `Entrance_to_Den_Ngoc_Son_...jpg` (mái, đầu đao, câu đối), `Huc_Bridge.jpg` + `Sunbeam_Bridge_Hanoi_1_...jpg` (đầu cầu phía bờ).

## Cầu (đọc từ ảnh)
- **Vồng thấp**, gần như cung tròn dẹt; hai đầu mặt cầu ngang với sân cổng. 16 cặp cột (15 nhịp, ~3 m/nhịp; vi.wikipedia) khớp ảnh đếm được. Mặt cầu cao nhất ~2,5–3 m trên mặt nước (mô hình: đầu 0,36 m, đỉnh 1,81 m so với đất; mặt hồ −0,6; `verify`).
- **Cột**: tròn Φ ~0,45 m, **sơn đỏ son, doãn chân ra ngoài ~7°** (nhìn ngang cầu), chân có **ống bê tông xám nhạt cao ~0,5 m trên mặt nước**, ố rêu ngay mực nước. Mỗi cặp cột đỡ **xà ngang đỏ**, trên có **2 xà dọc to** (xà mặt ngoài sâu ~0,5 m, sơn đỏ) + 2 xà trong; đầu cột có khối gỗ đỡ (corbel). Đèn pha đen gắn ngoài xà mỗi ~6 m.
- **Mặt cầu**: ván gỗ **chạy dọc theo cầu**, bản ~14 cm, nối đầu so le, màu nâu xám nhạt khi khô, xám tối khi ướt (mẫu 200/176/154 khô, 150/140/141 ướt), mòn sáng ở giữa, tối sát lan can. **Rộng ~3,2 m giữa hai lan can** (4 người đứng ngang, `verify`).
- **Lan can**: cột đại ở mỗi cặp cột (vuông ~0,2 m, cao ~1,2 m) có **mũ đèn lồng đỏ** (cổ, bầu phình, nắp phẳng, tổng ~0,3 m); giữa hai cột đại có 2 cột nhỏ chia 3 ô; **tay vịn bản rộng ~0,17 m** có gờ, thanh dưới tay vịn, thanh dưới; mỗi ô là **chữ X** (hai thanh chéo); một vài nhịp (ở đầu và giữa) thay chữ X bằng **tấm đỏ đặc** có chữ Hán vàng (không cần đọc được); thanh chống chéo ở cột đại ở hai đầu; chân lan can có tấm ván đáy. Màu đỏ son tươi (≈ 205/40/30), sơn bong nhẹ lộ gỗ nâu sẫm, vệt bẩn dọc.
- **Hai đầu**: phía đảo, mặt cầu đổ thẳng ra sân lát gạch trước Đắc Nguyệt Lâu; phía bờ, ra sân cổng Đài Nghiên (cầu ngang sân, có thể có 1–2 bậc).

## Đắc Nguyệt Lâu (cổng đền ở đầu đảo)
- Hai tầng: **thân cổng xám** (vữa xi măng xám ≈ 168/168/172, ám khói, rêu chân) rộng ~4,6 m, cao ~3,6 m, lối đi **rộng ~2,2 m, cao ~2,9 m, cuốn tròn** trong khung chữ nhật; 2 **cột đồng trụ** 2 bên cao ~5 m (thân vuông, hộp "đèn lồng" có ô nhỏ xanh, đỉnh có hoa sen đỏ). Dải gờ chạy ngang có 5 ô thông phong nhỏ. **Câu đối** (bảng trắng chữ đen) hai bên lối đi và trên cột.
- Tầng trên: ô **xanh ngọc nhạt** (≈ 120/195/215) rộng ~2,6 m, cao ~1,2 m, **cửa sổ tròn Φ ~0,95 m viền trắng** (nhìn xuyên), hai bên **chim phượng/long** đắp nổi xanh–vàng, bảng câu đối trắng 2 đầu.
- **Hai lớp mái ngói cong** (ngói nâu xám sẫm, mép dưới lộ xà gỗ đỏ nâu, **4 đầu đao uốn cuộn bằng vữa xám**), mái trên nhỏ hơn, giữa hai mái có băng vữa mang **bảng đỏ chữ vàng** (得月樓). Rộng mái dưới ~3,8 m.
- **Cánh tường** 2 bên (rộng ~1 m mỗi bên, cao ~2,6 m) có **tranh đắp nổi xanh** (rùa + sen bên trái, kỳ lân bên phải), mái ngói nhỏ 2 lớp, bảng trắng chữ đen, cột cuối có hoa sen đỏ; **lan can đá xám** thấp có ô hoa văn chạy loe ra phía cầu.
- Màu sân: gạch đỏ nâu cũ.

## Cổng đầu cầu phía bờ (Đài Nghiên / cổng Ngọc Sơn Từ)
- Cổng đá xám rộng ~4 m, lối đi cuốn tròn, **bảng trắng chữ đen** trên lối đi, hai cột đồng trụ cao, đỉnh có "nghiên" đá (nửa quả đào trên ba ếch, theo mô tả cũ); **tường thấp trắng-xám có ô vuông thông gió viền đỏ** chạy dọc bờ; **chòi bán vé gỗ nhỏ mái ngói** ở bên trái đầu cầu; kè bờ bê tông xám dốc xuống nước.

## Mô hình cũ sai gì
- Mặt cầu ván **ngang** có khe lớn (thật: ván **dọc**, khít); cột trụ thẳng đứng nâu xám trơn, **không có chân bê tông**, không xà đỡ đầu cột; xà chỉ 3 thanh vuông.
- Lan can: thanh đứng dày + 2 thanh ngang, mũ nhọn vàng (thật: mũ đèn lồng đỏ, chữ X, tay vịn bản rộng, tấm chữ vàng).
- Đắc Nguyệt Lâu: tường **vàng ocher/xanh rêu** (thật: xám), không có ô xanh phượng, không có cột đồng trụ, mái đỏ hai tầng dày; không có cánh tường tranh đắp, câu đối.
- Cổng đầu cầu phía bờ: cổng trắng nhỏ trơn, không chòi, không tường ô vuông.

## Còn khác ảnh thật
- Chữ Hán chỉ là nét giả; phượng/kỳ lân/rùa là hình đơn giản trong texture; đầu đao chỉ là chuỗi hộp cong; không có dây điện, đèn trang trí ban đêm, cây leo, người.
- Cột cầu không có độ nghiêng dọc; xà dưới chưa có chi tiết bu lông; kè bờ do `city.glb` lo.

## Chữ Hán trong texture (đọc từ ảnh, bake bằng font đi kèm Blender)
Font: `Noto Sans CJK Regular` trong `datafiles/fonts` của Blender 4.5 (giấy phép SIL OFL 1.1), chỉ vẽ vào texture, không đóng gói font.
| Chỗ | Chữ | Ảnh nguồn |
|---|---|---|
| Bảng đỏ giữa hai mái Đắc Nguyệt Lâu | 得月樓 (ảnh đọc trái→phải: 樓月得) | `C_ng_n_Ng_c_S_n.jpg` |
| Câu đối cạnh lối đi (trái / phải) | 塵境瀛洲有路通 / 靈湖弱水隨緣渡 (chữ thứ 3 vế trái trong ảnh khó phân biệt, lấy theo câu đối nổi tiếng "Trần cảnh Doanh Châu hữu lộ thông") | `C_ng_n_Ng_c_S_n.jpg`, `Entrance_to_Den_Ngoc_Son_...jpg` |
| Bảng hai bên ô xanh | 宛在水中央 / 不厭湖上月 | cùng hai ảnh trên |
| Bảng trắng cánh tường | 神龜洛書 / 龍馬河圖 | `C_ng_n_Ng_c_S_n.jpg` |
| Tấm đặc lan can cầu | 橋旭棲 (ảnh đọc trái→phải; tên cầu 棲旭橋) — `verify` chữ thứ 3 | `Ngoc_Son_Temple_on_Hoan_Kiem_Lake_9753135371_.jpg`, `On_Th_H_c_Bridge_25-12-2016.jpg` |
| Bảng trắng cổng bờ | 玉山祠 | `Sunbeam_Bridge_Hanoi_1_26721054549_.jpg` |
