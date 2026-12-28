# preview_poi.py

Cập nhật: 2026-12-23

**Mục đích**: ảnh Eevee kiểm lớp mặt tiền POI trên phố tổng hợp (7 nhà mỗi bên, lớp 0..6 theo x): bắc = lô xa (gen_lot + near), nam = nhà kit. Soup → `data/work/preview_poi/*.npz`, không xuất glb. Mặt tiền là vật liệu thay thế thô: dải cửa hàng vẽ trong shader web KHÔNG hiện ở đây.

## Bản đồ
`main` (ép `BG.typology` = nhà ống, bảng POI giả trong `PF._CACHE`), `scene` (5 ảnh poi_classes*.png).

## Liên quan
bldg.py, neardetail.py, signage.py, citygen.py, kit.py, poi_facade.py, preview_near.py

## Được dùng bởi
(chạy tay)
