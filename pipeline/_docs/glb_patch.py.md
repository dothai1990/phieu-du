# glb_patch.py

Cập nhật: 2026-12-30

**Mục đích**: Sửa JSON của GLB: vật liệu lá → alphaMode MASK, 2 mặt.

## Bản đồ
`set_alpha_mask`

## Liên quan
—

## Được dùng bởi
build_city.py (export tree models)
- 2026-12-18: dùng thêm cho `M_atlas` (city.glb): alphaMode MASK + doubleSided.

2026-12-30: `set_alpha_mask(..., double=True)`; `double=False` cho vật liệu lá một mặt của công trình.
