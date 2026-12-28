# preview_d28.py

Cập nhật: 2026-12-21

**Mục đích**: ảnh Eevee kiểm D28 (phố cổ có biển chồng chất / biển dọc / bạt / chậu cây, không chữ) -> `data/preview/d28_street.png` (camera 4 m giữa phố), `d28_street2.png` (gần tường, 2,6 m), `d28_street3.png` (chéo). Chạy: `blender -b -t 2 --python pipeline/preview_d28.py`. Chọn đoạn phố có tên dài >= 40 m ở khu phố cổ (y 350-700, |x|<450) có nhiều đỉnh near detail nhất; nạp ô `Bldg/Ground/Side/Near` quanh đó; mặt tiền = vật liệu giả của `preview_near.py` (ô cửa gạch), không phải shader web.

## Liên quan
preview_near.py (mats, soup_obj, render), signage.py (`set_roads`), groundgen.cell_of.
