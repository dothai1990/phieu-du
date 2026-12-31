# flybot_data.py (tools)

Cập nhật: 2026-12-31

Phần Python (không dùng GPU) của bot bay kiểm, `flybot.mjs` gọi.

## Lệnh
- `roads <vùng> <out.json>`: tim đường có bó vỉa (`groundgen.KERBED`, bỏ vạch qua đường, cầu, hầm) của mọi ô, đổi sang toạ độ cảnh web (x đông, z nam = −y của Blender), kèm nửa bề rộng `groundgen.road_w/2`. Nguồn: `data/work/<vùng>/tiles/*/prep.pkl` qua `pipeline/roadmask.load_all_roads` — máy không có dữ liệu dựng thì bot chạy thiếu phần kiểm đường.
- `sheet <list.json> <out.jpg>`: tấm ảnh tổng (3 cột 480x270 kèm nhãn), cần Pillow.

## Phụ thuộc
- `pipeline/roadmask.py`, `pipeline/groundgen.py`, Pillow.
