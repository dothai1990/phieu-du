# publish.py

Cập nhật: 2026-12-23

**Mục đích**: D18 P4 tối thiểu: đưa vùng staging đã kiểm vào `web/assets/regions/<id>/` an toàn.

**Bản đồ**: `PROTECTED` ({ha-noi}), `file_list`, `verify` (bytes + sha256 từng file region.json liệt kê), `publish(rid, stage_root, checked_fp, allow_protected)`, `is_published`.

**Logic / vì sao**: từ chối khi sha region.json staging khác bản đã qua kiểm tra; chép vào `data/work/<id>/publish/new`, kiểm lại, rồi đổi tên: live → `publish/prev`, new → live; đổi lần hai lỗi thì trả bản cũ về. Không bao giờ xóa live trước khi bản mới vào chỗ. Cùng ổ đĩa mới đổi tên được (kiểm trước). Rollback tay: đổi tên `publish/prev` về chỗ cũ. `materials.glb` không chép (dùng chung `web/assets/materials.glb`).

## Liên quan
`steps.run_publish`, `docs/D18_PLAN.md` (P4), `pipeline/check_tiles.py`.

## 2026-12-31: chặn ship mái quan sát
Trước khi chép, `roofobs.blocked` trên mọi `stage/regions/<vùng>/tiles/*`: có ô dựng từ sidecar không ship được (Esri) hoặc cờ đang bật file đó → `StepError`, không chép gì.
