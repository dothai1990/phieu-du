# hooks.py

Cập nhật: 2026-12-23

**Mục đích**: các chỗ lách tạm quanh code chung còn giả định ha-noi; chạy như tiến trình con `python -m pipeline.makeregion.hooks <lệnh>`.

**Bản đồ**: `HOME` (= tiles.REGION_ID), `has_lake`, `empty_glb`, `prepare_water` (không có hồ → water.glb rỗng + `stage_features/water.done` + cờ `water_placeholder`), `fix_region(reg, rid)` (tên/origin/bbox/style/spawns/attribution theo config, bỏ landmarks Hà Nội và water giả, tính lại totalBytes; ha-noi giữ nguyên), `fixup`, `regioncheck`, `main` (`poi`, `seam`, `fixup`, `regioncheck`, `manifest`).

**Logic / vì sao**: `attribution` chỉ lấy từ config để region.json staging và live (sau write_manifest) giống từng byte → bước publish không bị coi là cũ. `seam` đổi `tiles.ROOT` sang thư mục không có `prep.pkl` để bỏ phép so dây với bản v1 ha-noi. `manifest` thay `tiles.build_region` bằng bản gọi gốc rồi vá.

## Liên quan
README mục "Hook cần từ main", `pipeline/tiles.py` (`build_region`), `pipeline/build_city.py` (`tile_features`), `pipeline/poi_facade.py`, `pipeline/seam_check.py`, `pipeline/write_manifest.py`.


## D31/D29 hook (2026-12-24)
Cả 6 hook đã làm ở main nên file chỉ còn `HOME` và `has_lake` (ghi chú tóm tắt). Đã bỏ: poi, seam, fixup, regioncheck, manifest, water giả. `steps.py` gọi thẳng `poi_facade.py --region`, `seam_check.py --region`, `check_region.py --region --stage`, `write_manifest.py`.
