# Nhà quanh hồ đúng thật: dữ liệu tham chiếu mặt tiền (2026-12-24)

## Nguồn (đã kiểm khi chạy `pipeline/facade_ref.py`)
- OSM bản chụp `data/raw/osm/ha-noi/base_20261217/` (Overpass, ODbL). Thẻ ít: 7 425 nhà, chỉ 240 có `building:levels`, 24 có `building:colour`, 112 `heritage`, 18 `wikidata`, hầu hết `building=yes`.
- POI `data/raw/poi/ha-noi.json` (lớp tầng trệt glass/office/hotel/eatery/shutter/civic).
- Wikidata wbgetentities (P149 kiểu kiến trúc, P571 năm), CC0.
- Wikimedia Commons geosearch + imageinfo (giấy phép từng ảnh): 2 179 ảnh CC/PD có toạ độ trong vùng; 10 ảnh nhỏ tải về `data/raw/facades/thumbs/`. Commons trả 429 ở 1 lần/giây → nay 4 s/lần + Retry-After. `verify`: ảnh gắn theo vị trí máy ảnh (≤ 45 m), không chắc chụp đúng nhà đó (conf 0,2).
- Không dùng Google Street View, không Mapillary (cần token).

## Kết quả lần 1 (`data/raw/facades/ha-noi.json`)
Vùng 1 611 nhà (≤ 115 m bờ hồ hoặc ≤ 26 m tim 26 phố chính), bỏ 16 nhà biểu tượng (inventory.json) → 1 595 bản ghi:
tube_shop 1 420, french_shophouse 83, modern_lowrise 38, french_office 33, modern_tower 7, temple 6, french_villa 5, old_house 2, soviet_block 1.
Phần lớn theo LUẬT (conf 0,35–0,45): thẻ OSM quá thưa; chưa có phân loại bằng ảnh. Tập thể gần như biến mất khỏi vùng (đúng thực tế quanh hồ).

## Hạn chế + việc sau
- Tên phố khu Pháp / phố cổ đang viết cứng cho Hà Nội (`STREETS/FRENCH_Q/OLD_Q`, gốc toạ độ `LAT0/LON0`) → main yêu cầu làm CHUNG MỌI VÙNG (xem dưới).
- Tỉ lệ "nhà ống" 89 % có thể đúng (phố cổ + phố quanh hồ) nhưng phân biệt nhà Pháp nhỏ (shophouse) với nhà ống mới cần ảnh.

## Thiết kế làm chung mọi vùng (chưa làm)
- Đầu vào `pipeline/regions/<id>.json` (bbox, origin, country): vùng = nhà ≤ 26 m từ đường `highway` primary/secondary/tertiary/pedestrian có tên + ≤ 115 m từ mặt nước lớn; gốc toạ độ = origin của vùng.
- Phân loại không dùng tên phố: chỉ thẻ OSM, Wikidata, năm, diện tích, số tầng, POI, "cụm" (nhà gần nhà heritage/Pháp được tăng điểm Pháp theo khoảng cách), và ảnh.
- Bộ mặt tiền chọn theo `country` + thời kỳ: bảng `KITS = {"VN": {"colonial": 6 (Pháp), "shophouse": 7}, ...}`; chỗ trống cho kit khác (mã `_BA.y` còn trống: chỉ 6, 7 dùng; muốn thêm phải mở rộng bit, vd đưa kit vào `_BA.w` hoặc thuộc tính mới).
- Bộ phân loại ảnh (tuỳ chọn): CLIP zero-shot chạy máy (open_clip ViT-B/32, CPU ≤ 5 luồng) trên ảnh Commons gần nhà, nhãn "French colonial building", "modern glass tower", "narrow tube house with signs", "Soviet apartment block", "pagoda"... + màu trội (k-means trên vùng tường) → điền `style/colour` khi thẻ thiếu, conf = điểm CLIP × trọng số khoảng cách; hoặc vision LLM cho ảnh khó, kết quả cache theo tên file ảnh.

## Trạng thái làm chung mọi vùng (2026-12-24 18:40) <!-- facades-r2 -->
ĐÃ LÀM theo thiết kế trên (xem pipeline/_docs/facade_ref.py.md): vùng từ đường chính có tên + mặt nước lớn, khu phố theo cỡ lô (không tên phố), bộ theo nước (`KITS`, `meta.kits`). Chưa làm: phân loại bằng ảnh (CLIP), thêm bộ cho nước khác (cần mở rộng bit `_BA.y`).

## 2026-12-25: vì sao nhà Pháp quanh hồ vẫn ra khối xanh 'tập thể' <!-- facades-fix-1225 -->
Truy từng nhà trong khung các góc kiểm (`data/work/facades_fix/trace.py`, tia ngang từ camera views_fr.json vào nhà `prep.pkl` của ô; kết quả `trace_out.json`):
- **dth** (Đinh Tiên Hoàng / Lê Thạch): nhà gần nhất w704153626 (heritage 4, dữ liệu french_office 0,7, màu #F0D78C, tầng trệt dãy vòm) là nhà VÙNG CHI TIẾT (`b["detail"]`, zone.py: ≤ LAKE_NEAR từ hồ, mặt quay ra phố) → `make_lots` đặt `whole=True` → vẽ bằng bộ v1 `citygen.gen_building` + `kit.bay` (nhà ống: màu `pick_tint`, chớp xanh, điều hòa, chuồng cọp, dây). Mọi móc `[facades]` bỏ qua lô `whole` (style_typ, lot_colour, finish_lot, french_trim) → khối xanh nhiều cửa. Đây là đúng lời anh chê.
- **hangkhay**: 9 nhà đầu đều vùng chi tiết, dữ liệu tube_shop 0,4 → bộ v1 nhà ống (hợp kiểu, giữ).
- **trangtien / lelai**: lô thường, dữ liệu Pháp → mã 6 trong `_BA.y`, màu kem vào COLOR_0 (cells npz: TB 237,212,145) đúng. Nhưng shader mặc định `MODE 0` không chèn `FR_MAIN` → `sty = 6` rơi vào nhánh `st > 4.5` của `facade0` (tường hồi/phụ: cửa thưa tối, không trụ/gờ, tầng trệt không dãy vòm) → nhà Pháp có dữ liệu trông còn trơn hơn trước khi có móc.
- Màu không bị ghi đè ở POI/massing2/modernfacade (lô Pháp không qua các nhánh đó); `wlayout` không sinh chớp xanh cho lô dữ liệu — chớp xanh ở dth là của `kit.bay`.
Sửa: (1) `facadestyle.keep_detail` + bldg.make_lots: nhà chi tiết có kiểu Pháp/hiện đại/đền thành lô thường (30/167 nhà chi tiết ở Hà Nội); (2) frenchfacade.js: khi tắt bộ vẫn đổi mã 6/7 về 2/0.
