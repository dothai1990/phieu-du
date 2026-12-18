# Cây quanh Hồ Gươm: nghiên cứu loài và cách dựng

Cập nhật: 2026-12-18. Dùng cho `pipeline/trees.py`, `pipeline/treegen*.py`. Mục chưa kiểm chứng ghi `verify`.

## Nguồn
- OSM `data/raw/osm/trees.json` (830 nút): chỉ có `leaf_type=broadleaved` (180) và `denotation=avenue` (191); **không có species/genus/taxon** nên loài suy theo khu vực + tuyến phố.
- Kế hoạch cây xanh Hà Nội (tienphong.vn/moi-tuyen-pho-ha-noi-se-co-loai-cay-xanh-chu-dao-post1884468.tpo, 2026-10): nhóm "hồ xanh di sản" Hàng Khay, Lê Thái Tổ, Đinh Tiên Hoàng = lộc vừng, sấu, bằng lăng; Trần Hưng Đạo sấu; Lý Thường Kiệt phượng vĩ; Quang Trung, Hoàng Diệu xà cừ; Bà Triệu, Phố Huế sấu + lộc vừng; Nguyễn Du hoa sữa; Lò Đúc sao đen.
- Báo: vnexpress "Lộc vừng trải thảm đỏ bên hồ Gươm" (lộc vừng ven hồ), baodautu "ảnh Hồ Gươm mùa rực rỡ" (phượng, bằng lăng, muồng hoàng yến quanh hồ), vườn hoa Lý Thái Tổ ~100 cây 20 loài: sưa, vàng anh, thàn mát, bằng lăng, giáng hương, lộc vừng, đa, si, sữa (sggp.org.vn, nhandan.vn). Nghiên cứu cây phố quận Hoàn Kiếm (journal.vnuf.edu.vn): đa, si, bàng, sữa, vông thường do dân tự trồng.
- Liễu rủ ven hồ: hình ảnh quen thuộc (hanoitimes "heritage trees around Hoan Kiem lake" không tải được vì lỗi chứng chỉ) `verify` mật độ.
- Ảnh tham chiếu (CC BY / CC BY-SA / CC0, Wikimedia Commons): `data/raw/trees/refs/<loài>/{1,2,3}.jpg` + `refs.json` (URL, tác giả, giấy phép). Tải bằng `pipeline/treegen_refs.py`.

## Loài đã dựng (9)
| id | Tên | Tên khoa học | Dáng/ghi chú dựng | Đặt ở đâu |
|---|---|---|---|---|
| lieu | Liễu rủ | Salix babylonica | thân ngắn nghiêng, cành vòm, ~150 dải lá rủ (thẻ crossed) | sát bờ hồ (<6,5 m), dãy ven hồ |
| locvung | Lộc vừng | Barringtonia acutangula | thân thấp nghiêng ~2,5 m về phía nước (yaw hướng ra hồ), tán tròn dày; biến thể 2 có chùm hoa đỏ rủ | bờ hồ, Hàng Khay/Đinh Tiên Hoàng/Lê Thái Tổ/Bà Triệu |
| si | Si, đa | Ficus microcarpa / F. virens | thân to có bạnh vè, tán rộng phẳng, rễ khí sinh (ống mảnh + rèm thẻ) ; biến thể 3 = cổ thụ cao ~20 m | ven hồ (một nửa số si thành cổ thụ), vườn hoa, phố |
| sau | Sấu | Dracontomelon duperreanum | thân thẳng, tán bầu dục cao, lá kép lông chim | Trần Hưng Đạo, Tràng Tiền, Đinh Tiên Hoàng, Hàng Khay, Bà Triệu... |
| xacu | Xà cừ | Khaya senegalensis | cao 15-21 m, tán rộng, lá kép bóng sẫm | Quang Trung, Tràng Thi, Hàng Bài, Hai Bà Trưng |
| phuong | Phượng vĩ | Delonix regia | tán dù, lá kép 2 lần mảnh; biến thể 2 đang nở hoa đỏ | Lý Thường Kiệt, vườn hoa, bờ hồ |
| bang | Bàng | Terminalia catappa | tán tầng ngang, lá to hình trứng ngược thành hoa thị | phố cổ, Lê Thánh Tông, vườn hoa |
| sua | Sưa | Dalbergia tonkinensis | thân thanh, tán thưa sáng, lá kép nhỏ | vườn hoa Lý Thái Tổ, Lê Thánh Tông |
| banglang | Bằng lăng | Lagerstroemia speciosa | vỏ nhẵn loang, tán tròn; biến thể 2 nhiều thân, có chùm hoa tím | bờ hồ, Lê Thái Tổ, Hàng Khay |
Chưa dựng: muồng hoàng yến, hoa sữa, gạo, sao đen, nhội (xem "Còn lại"). Bảng phố -> loài nằm trong `pipeline/trees.py` (STREETS); các tuyến không có trong kế hoạch là quy tắc ước lượng `verify` bằng ảnh phố.

## Dựng
Mọi thứ vẽ thủ tục (không dùng điểm ảnh ảnh thật): lá/hoa/rễ vẽ bằng PIL (`treegen_tex.py`, atlas 2048 px, 15 ô); vỏ cây = ambientCG CC0 Bark001/002/003/004/006/007/009/011/012 (`treegen_fetch.py`, ảnh gốc `data/raw/trees/bark/`). Hình học: ống thân + cành đệ quy 3 cấp + thẻ lá, có thuộc tính gió `_WIND` (lắc cành, rung lá, rủ), AO đỉnh, pháp tuyến lá làm mượt hướng ra ngoài.
