# pipeline/styles

Cập nhật: 2026-12-21 (D18 P3b)

Phong cách theo vùng: mỗi vùng (`pipeline/regions/<id>.json`, khóa `style`) chọn một module ở đây. Hiện có `hanoi.py` (số liệu cũ của bldg.py/trees.py, không đổi hình). Thêm vùng mới = thêm `<tên>.py` cùng tên biến + đặt `style` trong JSON vùng; `styles.load(name)` (trong `__init__.py`) nạp, `bldg.use_style` / `trees.use_style` gắn.

## Index file
- `__init__.py` — `load(name)`.
- `hanoi.py` — style Hà Nội (docs: `_docs/hanoi.py.md`).

## Liên kết
`pipeline/bldg.py`, `pipeline/trees.py`, `pipeline/tilebuild.py` (`use_style`), `pipeline/regions/ha-noi.json`; kế hoạch `docs/D18_PLAN.md` 2.6.
