# Hồ Gươm 3D — MASTER

Khu Hồ Gươm 3D trên trình duyệt, điều khiển bồ câu bay dạo. Quyết định: [docs/SPEC.md](docs/SPEC.md). Trạng thái: [HANDOFF.md](HANDOFF.md).

## Bản đồ thư mục
| Thư mục | Nội dung |
|---|---|
| `pipeline/` | Script Python chạy trong Blender (BlenderGIS) → sinh `.glb` |
| `data/raw/` | Dữ liệu tải về (OSM, ảnh nền, texture) — cache, không sửa tay |
| `web/` | Game three.js (`index.html`, `src/`, `vendor/three`, `assets/`) |
| `docs/` | SPEC, nghiên cứu (`docs/research/`), BUILD (cách dựng lại từ đầu) |

## Công cụ
- Blender 4.5.18 portable: `D:/Users/thaidv/tools/blender/blender-4.5.18-windows-x64/blender.exe`, BlenderGIS zip: `D:/Users/thaidv/tools/blender/BlenderGIS-master.zip`
- Node 22 (không có trên PATH): `D:/Users/thaidv/AppData/Local/qwen-code/node/node.exe`; Chrome đã cài (dùng chụp màn hình headless).
- Mạng công ty: tải bằng PowerShell `Invoke-WebRequest` (dùng kho chứng chỉ Windows). curl trong bash lỗi kiểm tra thu hồi chứng chỉ.

## Cách chạy
- Chơi: `D:/Users/thaidv/AppData/Local/qwen-code/node/node.exe web/serve.mjs` → mở địa chỉ in ra (8765 bận thì tự nhảy cổng).
- Dựng lại asset: `docs/BUILD.md`. Chi tiết game, tham số debug, selftest: `web/README.md`.

## Quy ước
- **Địa điểm có ảnh xem trong game phải giống ảnh.** Người chơi so được mô hình với ảnh thật ngay tại chỗ. Vì vậy mỗi địa điểm trong `web/assets/places/places.json` phải qua một vòng so khớp mô hình với ảnh bên ngoài của chính nó, cùng góc chụp nếu có toạ độ, rồi mới coi là xong. (anh chốt 2026-12-28)
- **Skill dựng địa danh là tài liệu sống.** Hồ Gươm chưa dựng xong. Mỗi khi đổi bước dựng, nguồn dữ liệu, tài sản, phép kiểm, quy tắc hay giá trị chất lượng thì phải cập nhật skill ngay trong cùng lượt sửa. Skill nằm ở `~/.claude/skill_store/<tên>/`, bản cài vào repo nằm ở `.claude/skills/`. Mọi giao việc cho agent phải ghi rõ việc cập nhật skill này. (anh chốt 2026-12-28)
- Hệ tọa độ, tên file asset, tên animation: mục "Hợp đồng" trong SPEC — sửa SPEC trước khi đổi.
- Việc chạy lâu: ≤5 luồng, ghi nguyên tử + `.done`, chạy lại là làm tiếp.
- Chữ trên giao diện: tiếng Việt ngắn, phổ thông.

## Lộ trình vùng mới (anh chốt 2026-12-28)
- Khi dựng thành phố khác, việc **quan trọng nhất** là các toà nhà điểm nhấn, landmark và điểm tham quan của nơi đó.
- Hướng làm: biến `pipeline/landmarks/` thành bước chung cho mọi vùng. Tự lập danh sách điểm nhấn xếp theo hạng (OSM tourism/historic + Wikidata), rồi dựng mô hình theo hạng.
- Sau đó mới tới bộ phong cách kiến trúc vùng, màu mặt tiền lấy từ ảnh Mapillary, tường/cổng/sân/ao lấy từ OSM, và loài cây theo khí hậu.
- Hồ Gươm vẫn làm trước để chuẩn engine (quyết định 2026-12-24).
- Quy trình + checklist đủ mọi dữ liệu cần cho nơi mới: skill `dung-dia-danh` (gốc `D:/Users/thaidv/.claude/skill_store/dung-dia-danh/`: `SKILL.md`, `references/checklist.md`, `references/hoguom-sources.md`).

## Plugin / MCP
- Plugin: không cần
- MCP: không cần
- Skill: dung-dia-danh
- Bật trên giao diện (claude.ai / /plugin, anh tự bật): không cần
- Ghi chú: —
- Duyệt: 2026-12-28 (áp dụng từ phiên sau; bật/tắt bằng `project_tools.py apply`)

