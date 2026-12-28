# propgeo.py

Cập nhật: 2026-12-23

**Mục đích**: bộ hàm dựng hình cho đồ vật nhỏ có độ dày thật (đồ trên mái + đồ gắn tường), viết trong khung cục bộ `Xf` rồi đổi sang tọa độ Blender. Dùng chung cho prop instancing (khung gốc) và mặt tiền (`Xf.wall(f, u, w, v)`: x dọc tường, y ra ngoài, z lên).

## Bản đồ
- `Xf` (P điểm, D hướng, sub khung con, rotz, wall) · `quad`, `tri` · `bbox` (hộp vát cạnh: 12 tam giác thường, 44 khi vát; `skip` bỏ mặt) · `lathe` (mặt tròn xoay theo profile (r, z), màu theo từng điểm) · `disc`, `ring` (vòng lưới quạt) · `fillet` (bo góc ống) · `tube` (ống quét theo polyline, khung vận chuyển song song) · `rod`.

## Liên quan
citygen.Soup (quad/tri_hint), prim.py (Fr, col4, shade).

## Được dùng bởi
propmodels.py, neardetail.py (mái che, biển dọc), signage.py (chậu, cột bạt, tay biển).

## Ghi chú
Không có ngẫu nhiên. Pháp tuyến được truyền qua `X.D(...)` để quad lật đúng chiều.
