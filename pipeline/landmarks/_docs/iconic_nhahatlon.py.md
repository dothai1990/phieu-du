# iconic_nhahatlon.py

Cập nhật: 2026-12-29 (dựng lại Nhà hát Lớn theo ảnh Commons, file riêng để không đụng agent khác)

Mô hình tay Nhà hát Lớn Hà Nội (node `NhaHatLon`, chân nhà OSM `w37933050`). Chạy trong Blender; `iconic.py` gọi qua `BUILDERS['NhaHatLon']` (lambda `__import__`, nạp muộn nên không vòng import). Dùng kit `iconic.K` (obox, window, panel), `sq_dome`, `stairs`, `axis_frame`, cùng bộ vật liệu `iconic.mats()` (không ảnh dán mặt tiền).

## Bản đồ
- Hằng: `H = 17` (gờ chính), `POD = 2,04` (bục = 12 bậc × 0,17), `PW = 6,4` (rộng lầu góc).
- `_col`: cột trắng (đế vuông, thân tròn 10 cạnh, đầu cột loe). `_balustrade`: tay vịn + con tiện trắng. `_dome`: vòm vuông đá đen (`sq_dome`) + đèn lồng trắng + chóp vàng.
- `nha_hat_lon(k, pts)`:
  - Khung `axis_frame(pts, (-1, 0.27))`: mặt chính quay tây, nhìn xuống phố Tràng Tiền (ảnh 06/07). `W` ≈ 34 m.
  - Thân vàng cao 17 m, bục đá, băng tầng 7,5 m, gờ + diềm trắng, lan can trắng quanh mái bằng.
  - Mặt bên/sau: mỗi nhịp ~4,3 m có cửa vòm tầng dưới + cửa vòm cao tầng trên, giữa các nhịp là trụ áp tường trắng cao suốt 2 tầng (ảnh 01/08). Chỗ OSM lồi ra ở giữa hai bên (lối vào bên) có vòm nhỏ + mái che đá đen trên cột sắt.
  - Mặt chính: 2 lầu góc (1 cửa mỗi tầng, trụ góc trắng, cửa tròn tầng mái, vòm chuông đá đen + đèn lồng + chóp); giữa là hàng cột lớn 5 nhịp, cột đôi ở hai đầu, đứng trên bục; sau hàng cột là 5 cửa vòm tối và tầng trên cửa vòm + lan can ban công; dầm trắng trên cột; bậc thềm rộng 12 bậc; mái có mảng trán giữa + 2 cột cờ.
  - Sau mặt chính: vòm lớn đá đen trên khán phòng (đỉnh ~29,5 m, đèn lồng + chóp tới ~32 m) + khối sân khấu phía sau, mái hông nóc ~30 m.
- Tam giác LOD0: 10 903 (ngân sách `BUILD_HAND` 30k).

## Nguồn số đo
- Wikipedia: dài 87 m, rộng 30 m, cao nhất 34 m. Ảnh Commons: `data/raw/landmarks/refs/opera_1229/NhaHatLon/` + `refs.json` (giấy phép, tác giả); tờ ảnh `data/work/lm_opera_1229/refs_sheet_NhaHatLon.jpg`.
- Tỉ lệ gờ chính 17 m lấy từ ảnh chính diện (rộng 34 m : cao tới gờ ~1 : 2). `verify`: độ cao vòm khán phòng, khối sân khấu.

## Liên quan
- `iconic.py` (K, `facade` kit, `sq_dome`, `stairs`, `axis_frame`, `mats`), `bl_common.py` (Builder.frustum/cyl).

## Được dùng bởi
- `iconic.py` `BUILDERS['NhaHatLon']` → `build_iconic.py`, `build_landmarks.py`.
