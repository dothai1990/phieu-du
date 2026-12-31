# glass.js

Cập nhật: 2026-12-24

**Mục đích**: nhánh vẽ nhà hiện đại (kiểu 3, tường mặt tiền kind 0) cho `buildingmat.js`: mặt kính có chiều sâu giả + kính màu + khung + phòng sau kính, khớp với hình thật của `pipeline/modernfacade.py`. Chỉ là chuỗi GLSL, không lấy mẫu texture. `?glass=0` = mã cũ (so A/B).

## Bản đồ
- `GLASS_ON` (`?glass=0` tắt).
- `GLASS_DECL`: biến toàn cục `gTnt` (màu kính), `gTW` (phần kính của điểm ảnh, để nhuộm sau khi vẽ phòng), `gMG` (cờ kính hiện đại), `gFK`/`gFG` (tỉ lệ kính + hệ số màu khi ở xa), `gGN` (nghiêng mặt kính từng ô).
- `GLASS_MODERN`: thân `if (st > 2.5 && st < 3.5)` trong `facade0`. Hệ mặt chọn theo `fract(seed*0.53)`: < 0,45 tường kính liền (đố dọc chạy suốt, ô dưới cửa là kính sơn mặt sau), < 0,8 dải cửa (đố chỉ trong dải kính, dải tường bê tông + vệt tối sàn), còn lại cửa lỗ (trụ tường 0,56 m giữa các ô, khung mảnh). Nhịp ô `L/round(L/1,6)` = `wlayout.bay_width(3)`. Màu kính `fract(seed*0.29)`: xanh lục lam / đồng / xám / xanh dương / xanh nhạt. Màu khung `fract(seed*0.413)`: bạc / xám đậm / đen / đồng. Trong kính: phòng tối, rèm cuốn ở độ cao ngẫu nhiên (~50 % ô), bóng trong dưới thanh ngang trên + cạnh đố, bụi trên bậu; khung có một cạnh sáng (đọc như đố dày 5–15 cm); vệt bẩn chảy dưới chân đố xuống dải tường; tầng trệt: kính cửa hàng + đố 10 cm + chân tường 0,5 m + thanh ngang đầu.
- `GLASS_ROOM` (chỉ khi interior bật): điền khe phòng xa của interior.js (`gIntW, gIQ, gIH, gIS, gIF, gAe`), phòng rộng 2 ô kính (cửa lỗ: 1 ô); `INT_FAR_APPLY` trong `atFinish` vẽ phòng → KHÔNG thêm lần gọi `intRoom`.
- `GLASS_TINT`: trong `facade()` sau `atFinish`: nhuộm phòng + kính bằng màu kính (truyền qua ~62 %).
- `GLASS_FAR` / `GLASS_FARGL`: ở xa, `facadeFar * gFG` (tối/ngả màu kính theo tỉ lệ kính) và vẫn giữ phản chiếu (`gGlR ≥ 0,6·gFK·fade`).
- `GLASS_NRM` / `GLASS_STREET` (trong `GLASS_REFL` của buildingmat): pháp tuyến nghiêng ±1,4° theo từng ô (méo phản chiếu như kính thật); tia phản chiếu nằm ngang → dải nhà bên kia đường (đường chân trời băm theo góc, hàng cửa sổ), tối hơn bầu trời.

## Liên quan
buildingmat.js (8 chỗ móc ghi `[glass]`), interior.js (khe phòng xa), pipeline/modernfacade.py (cùng công thức chọn hệ mặt / màu khung / nhịp ô / cao dải).

## Được dùng bởi
buildingmat.js

## Ghi chú
- Đổi công thức chọn hệ mặt / màu khung / nhịp / `spandrel` / `hd` thì PHẢI đổi cả `pipeline/modernfacade.py` (hình đố thật lệch với đố vẽ).
- Khóa chương trình buildingmat thêm `g1`.

## 2026-12-30: `?winsoft=1` + `?glass2=1` (mặc định TẮT, chờ main duyệt)
- File này giờ giữ thêm GLSL cửa sổ: `WS_*` (mép bo/lệch, bóng viền, khe khung, vệt bẩn dưới bậu; chèn vào `atRun` của buildingmat.js và shader `M_facadeAtlas`), `G2_*` (kính: lệch từng ô, trời ở nửa trên, dãy nhà đối diện trong phản chiếu), `patchNearGlass(root)` (vá `M_glass` màu phẳng: đố mảnh, rèm/phòng tối, phản chiếu; gọi từ `useAtlasOnNear`, chỉ near root).
- `nearVertex` lấy toạ độ thế giới từ `mvPosition` (đúng cả batching/instancing). Khi cả hai param tắt, shader giống hệt bản trước.
- Chưa phủ: kính vẽ kiểu French kit (`?fkit`). (`M_IcoGlass`: xem 2026-12-30 t1230 bên dưới.)
- 2026-12-30 (main): GLASS2 now ON by default (?glass2=0 = old); WINSOFT stays opt-in (?winsoft=1) until a close-up check.
- 2026-12-30 (t1230 lmtex): `patchNearGlass(root, isGlass)` nhận hàm chọn tên vật liệu (mặc định `M_glass`); MỚI `patchLandmarkGlass(root)` = cùng shader GLASS2 (đố 0,66×1,1 m, phòng tối/rèm, phản chiếu trời + dãy nhà) cho `M_IcoGlass*` của landmarks.glb; `?lmglass=0` = cũ. CẦN main.js gọi `patchLandmarkGlass(landmarks)` sau `prepareStatic(landmarks…)` (chưa móc — agent không sở hữu main.js). glb mới cũng có COLOR_0 màu từng ô kính (bl_common.weather).
