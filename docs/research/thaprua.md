# Tháp Rùa (Turtle Tower) — tham chiếu ảnh thật cho mô hình 3D

Cập nhật: 2026-12-18. Dùng cho `pipeline/landmarks/thaprua.py` (+ `thaprua_tex.py`). Số chưa kiểm ghi `verify`.

## Nguồn ảnh (đã cache)
- 25 ảnh ban ngày từ Wikimedia Commons (thư mục "Category:Turtle Tower"), bản 1600–1920 px, ở `data/raw/landmarks/refs/thaprua/`; `refs.json` ghi file, trang Commons, tác giả, giấy phép, ảnh cho thấy gì. Giấy phép: CC0, CC BY 2.0/4.0, CC BY-SA 2.0/3.0/4.0, Public domain. Tải bằng Python urllib + ssl mặc định (curl bash lỗi TLS).
- **Không dùng điểm ảnh của ảnh nào làm texture** (ảnh xa, chỉ ~250 px/tháp). Texture là **vẽ thủ tục** (numpy) theo màu lấy mẫu từ ảnh → không cần ghi công ảnh trong game. Ảnh chỉ để tham chiếu hình dạng/màu; tác giả vẫn liệt kê trong `refs.json`.
- Ảnh chính để đọc chi tiết: `Th_p_R_a_5.jpg` (góc nhìn, tầng 2–4, rồng), `Turtle_Tower_Hoan_Kiem_Lake_Hanoi_3531374428_.jpg` (mặt dài chính diện), `Thap_Rua_Tottoise_Tower_..._2_38465802112_.jpg` (mặt dài có cửa tròn + bậc thềm), `Turtle_Tower_c2006.jpg` (mặt ngắn phía Nam), `Hoan_Kiem_Lake_with_Thap_Rua_..._3695178852_.jpg`.

## Số đo và lịch sử (đã đối chiếu 2026-12-18)
- vi.wikipedia "Tháp Rùa" (https://vi.wikipedia.org/wiki/Tháp_Rùa): khởi công 1886 (hoàn thành 1886–1891 tùy mục), móng cao 0,8 m, **tổng cao 8,8 m** từ nền gò, tầng 1 **6,28 × 4,54 m**, tầng 2 4,8 × 3,64, tầng 3 2,97 × 1,9, tầng 4 (vọng lâu) vuông 2 m; cửa vòm cuốn nhọn: tầng 1 và 2 có 3 cửa mỗi mặt Đông/Tây, 2 cửa mỗi mặt Bắc/Nam; tầng 3 một cửa tròn Φ0,68 m ở mặt Đông; lan can quanh mái hai tầng dưới; gò ~350 m². (Wikipedia en chỉ nói "three-story", Gothic + Việt cổ; 1890 người Pháp đặt tượng Nữ thần Tự do thu nhỏ trên đỉnh, gỡ 1945.)
- **Khác biệt ảnh/Wikipedia**: từ ảnh, tầng 2 chỉ hẹp hơn tầng 1 chút (~0,92× bề ngang, không phải 0,76×). Số "4,8 × 3,64" của Wikipedia có thể là cả tầng 3. Mô hình theo **ảnh** (tầng 2 ≈ 5,8 × 4,1 m `verify`), tổng cao vẫn 8,8–8,9 m. Đỉnh tháp trong ảnh KHÔNG có sao 5 cánh: là viên ngọc/hồ lô nhỏ trên bệ giữa nóc, hai bên là hai con rồng.
- Hướng: OSM way 178995269 (6,3 × 4,5 m) trục dài Bắc–Nam → mặt dài (3 cửa) quay Đông/Tây, mặt ngắn (2 cửa) quay Bắc/Nam. Ảnh khớp: ảnh 75 (c2006) chụp từ phía Nam thấy mặt ngắn 2 cửa, cầu Thê Húc đỏ phía sau; ảnh có Bưu điện Hà Nội sau lưng từ bờ Tây thấy mặt dài. **Giữ nguyên hướng và vị trí hiện tại** (không có gì chứng minh sai).
- Cửa tròn tầng 3 chỉ có **một** mặt dài (ảnh 2/1 thấy cửa tròn, ảnh 3531374428 mặt đối diện không có) → theo Wikipedia là mặt **Đông**; bậc thềm 3 bậc trước cửa giữa cũng ở mặt này.

## Mô tả chi tiết (đọc từ ảnh)
Từ dưới lên (đo tỉ lệ trên ảnh chính diện, quy ra mét theo bề ngang tầng 1 = 6,28 m; `verify` ±10%):
1. **Chân đế**: 2 bậc đá vữa, tổng ~0,6–0,7 m, nhô ~0,3 m quanh tháp. Mặt Đông có 3 bậc thềm trước cửa giữa. Sát chân có 4–6 đèn pha đen (hiện đại, thêm vài hộp đen nhỏ).
2. **Tầng 1** (cao ~2,3 m): tường vữa có **hốc chìm hình chữ nhật** (sâu ~5–8 cm) chứa **cửa vòm nhọn** (kiểu Gothic: hai cung tròn, đỉnh nhọn). Giữa các hốc là **trụ đứng** rộng ~0,6 m, góc là trụ góc to hơn ~0,55–0,9 m. Mặt dài: hốc 1,0 | **hốc giữa 1,8 m** | 1,0; cửa ngoài rộng ~0,8, cửa giữa ~1,4 m; đỉnh cả ba cửa gần cùng độ cao (~1,85 m trên sàn); đỉnh hốc phẳng cao hơn đỉnh cửa ~0,2 m. Mặt ngắn: 2 hốc, cửa ~1,0 m. **Cửa xuyên thủng** (nhìn thấy cây phía sau qua cửa giữa 2 mặt) → bên trong là phòng rỗng, tường trong vữa sáng, có ít đồ thờ/thang. Sàn trong = mặt chân đế.
3. **Gờ mái 1**: bệ phẳng nhô ~0,2 m, 3 lớp gờ (~0,28 m). Trên đó là **tường chắn thấp ~0,4 m** (dày ~0,15, cách mép ~0,1) với **cột trụ có mũ** ở góc và giữa đoạn, giữa các trụ là **ô chữ nhật nâu đỏ** (gạch/vữa son, ~0,2 m cao). Không có mái ngói cong ở tầng 1 và 2 — đó là sân thượng phẳng (ảnh cũ nhầm thành mái cong).
4. **Tầng 2** (cao ~1,5–1,6 m): giống tầng 1 nhưng nhỏ hơn, chỉ hẹp hơn ~0,25 m mỗi bên so với tầng 1; hốc 1,0 | 1,7 | 1,0, cửa 0,7 | 1,25 | 0,7, đáy cửa cao khỏi sàn ~0,2 m (bị tường chắn che phần dưới); cũng xuyên thủng. Mặt ngắn 2 cửa.
5. **Gờ mái 2 + lan can**: gờ 2 lớp ~0,2 m, trên có **lan can con tiện** (con tiện nhỏ, cao ~0,5 m) và **cột trụ có mũ** ở góc và giữa đoạn.
6. **Tầng 3** (cao ~1,1–1,2 m, lùi vào, ~3,1 × 2,1 m): tường đặc, vữa loang, **có cửa tròn Φ0,68 m mặt Đông**; các mặt khác có **cửa sổ chữ nhật nhỏ** với **đầu hồi cong** nhỏ nhô ra (mặt Tây và mặt ngắn). Trên là **mái ngói thấp bao quanh** (cao ~0,4 m, ngói âm dương sẫm nâu-xám, mép mái nhô, đầu góc cong nhỏ).
7. **Tầng 4 / vọng lâu** (cao ~0,6–0,7 m, ~2,6 × 1,7 m): thân hộp thấp, mặt dài có **khung chữ nhật trắng loang** (bảng chữ), mặt ngắn có **huy hiệu tròn nổi**. Không có cửa vòm.
8. **Mái trên cùng** (cao ~0,8 m): mái ngói bốn mái, nóc có **gờ bờ nóc**, hai đầu **đầu đao cong lên**; trên nóc **hai con rồng uốn chữ S** xếp mảnh sứ xanh-trắng, đầu ngẩng ra hai phía, chính giữa **bệ nhỏ + viên ngọc/hồ lô** màu tối.
9. **Màu và vết bẩn**: vữa xám trắng ngả ấm (R≈205 G≈198 B≈188 vùng sáng; ảnh bù sáng nên game dùng ~190/184/172), **loang xám đen/xanh rêu thành vệt dọc chạy xuống từ gờ mái và từ đỉnh vòm cửa**, mảng bong tróc lộ vữa tối hơn, **sẫm hơn ở nửa dưới** (ẩm, rêu xanh sát chân đế, mép trên gờ mái đen). Tầng 3–4 vệt đen dày hơn (olive-xám-đen, ~90/82/70). Mái ngói nâu-xám tối (~110/103/104), ô tường chắn nâu đỏ (~150/132/129 trong ảnh sáng). Mép gờ tối.
10. **Cây mọc trên tháp**: bụi/cây non nhỏ ở lan can tầng 1 (giữa mặt Đông) và góc lan can tầng 2.

## Gò (islet)
- OSM way 9566428 (`place=islet`) ~22 × 26 m, dùng nguyên đường viền. Ảnh cho thấy gò **dẹt, thấp sát mặt nước (~0,3–0,5 m), phủ cỏ cao và lau/sậy vàng-xanh**, **không thấy viền đá** (cỏ rủ xuống nước), không có cây to; tháp ở giữa. Vài đèn pha đen quanh chân tháp.
- **Mô hình cũ sai**: viền đá lộ trên mặt nước; cây đa to + 2 cây tròn + bụi cầu trên gò (ảnh không có); tháp màu vàng nâu; tầng 1–2 có mái cong và đầu đao lớn; lan can trắng như hàng rào; cửa 3-2 nhưng cùng cỡ, không hốc chìm/trụ; không có rồng/hồ lô, có sao đỏ; cửa tròn tầng 3 nhưng thân tầng 3 vuông vức sạch; tường sạch, không vệt rêu.
