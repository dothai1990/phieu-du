# preview_win.py

Cập nhật: 2026-12-19

**Mục đích**: ảnh Eevee kiểm cửa thật: chọn ô phố cổ có nhiều ô cửa atlas nhất, máy ảnh cách tường ~8 m, cao 5 m, nhìn ngang vào tường (thẳng + xiên 0,6 rad) → `data/preview/c_near_front.png`, `c_near_oblique.png`. Tường phẳng không vẽ cửa; `M_facadeAtlas` = `albedo_2k.jpg`.

Chạy: `blender -b -t 3 --python pipeline/preview_win.py`. Dùng hàm của preview_near.py (đã bọc `if __name__ == "__main__"`).
