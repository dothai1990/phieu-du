# web/src/

Cập nhật: 2026-12-21

Mã game (ES modules, không build step). Tài liệu từng file: `_docs/<file>.md`. Tổng quan game, cờ URL, hiệu năng: `../README.md`.

| File | Việc |
|---|---|
| `main.js` | Khởi động, nạp asset, vòng lặp, warm-up, nối mọi phần |
| `startscreen.js` | Màn "Bạn muốn đến đâu?" (D29): nơi đã dựng theo thành phố, tìm + dựng nơi mới qua `/api`, tiến độ, bám lại sau khi tải lại trang, [_docs/startscreen.js.md](_docs/startscreen.js.md) |
| `startscreen.css` | Kiểu màn chọn nơi, [_docs/startscreen.css.md](_docs/startscreen.css.md) |
| `config.js` | Thông số chất lượng (Thấp/Cao/Tối đa), bay/đi, biên vùng bay |
| `stage.js` | Renderer, ánh sáng, HDRI, hậu kỳ (AO, bloom, grade, AA), DPR thích ứng, sương rìa |
| `maxfx.js` | Hiệu ứng riêng mức Tối đa (tia nắng, DOF) |
| `nearfx.js` | Lắp bóng tiếp xúc + TAA vào chuỗi hậu kỳ theo mức (Cao/Tối đa) |
| `contactshadow.js` | Pass bóng tiếp xúc trên màn hình (tia ngắn về phía nắng trong depth) |
| `prof.js` | Bảng đo tải `?prof=1`: GPU ms từng lượt vẽ, lượt vẽ, tam giác, nút Chép |
| `taa.js` | Pass khử răng cưa theo thời gian (lệch camera, chiếu ngược, kẹp láng giềng) |
| `assets.js` | Đọc manifest, nạp glb, gộp tile, tách lưới va chạm |
| `world.js` | BVH va chạm, raycast lưới 64 m; `addMesh/addTile/removeTile` cho tile |
| `stream.js` | Bộ tải/gỡ tile 200 m (`?stream=1`, D18) |
| `landmarkcull.js` | Ẩn landmark khi ô đất của nó chưa gắn (hết hộp lơ lửng ở Thấp); `?lmcull=0` tắt |
| `materials.js` | Kho vật liệu dùng chung cho tile (`materials.glb`, mồi làm nóng shader) |
| `streamtest.js` | Nhóm selftest tải ô |
| `bounds.js` | Hình dạng vùng bay: `RectBounds` (v1), `TileMaskBounds` (mặt nạ tile + cắt theo bbox dữ liệu), [_docs/bounds.js.md](_docs/bounds.js.md) |
| `player.js` | Vật lý bay/đi, điều khiển D26, camera, biên D27 |
| `input.js` | Bàn phím/chuột, khóa con trỏ, nhìn tự do |
| `places.js` | Tên địa điểm gần chim: bán kính, chống nhấp nháy, 6 khung kiểm 1 lần (D32) |
| `gallery.js`, `places.css` | Thông báo tên nơi + bộ ảnh thật (P, Esc, mũi tên, vuốt); game dừng khi mở (D32) |
| `leaveguard.js` | Hộp hỏi khi đóng tab lúc đang bay + khoá phím W ở toàn màn hình (F) (D32) |
| `pigeon.js` | Mô hình + hoạt ảnh nhân vật (đổi được, D19) |
| `characters.js` | Chọn/nạp nhân vật: Chim Lạc, Hạc, Cò trắng, Bồ câu (D19) |
| `buildingmat.js` | Shader mặt tiền/mái thủ tục, làm cũ, cửa ảnh (2 ô lấy mẫu), mặt đường |
| `facadeatlas.js` | Atlas ảnh cửa thật (D24), gắn cho cửa 3D near |
| `neardetail.js` | Bật/tắt chi tiết gần camera theo ô 100 m, bảng tra chặn cửa vẽ |
| `props.js` | Đồ trên mái (instancing theo ô) |
| `trees.js`, `treemat.js`, `treemid.js`, `treeimp.js` | Cây: LOD0 / mid / impostor, vật liệu lá, gió |
| `grass.js`, `groundmat.js` | Cỏ 3D instanced, vật liệu nền cỏ/đất |
| `interior.js` | Phòng giả sau kính (interior mapping, chỉ toán): dùng chung cho cửa vẽ ở tường xa và kính cửa 3D gần; chỉ Cao/Tối đa |
| `glass.js` | Nhà hiện đại mặt kính (chuỗi GLSL cho buildingmat.js): tường kính liền / dải cửa / cửa lỗ, kính màu, khung, rèm, bụi, phòng sau kính (khe xa của interior.js), phản chiếu nhà bên kia đường; `?glass=0` mã cũ ([_docs/glass.js.md](_docs/glass.js.md)) |
| `frenchfacade.js` | Bộ mặt tiền Pháp (trụ, gờ, đầu vòm, lan can, tầng trệt dãy vòm) + nhà ống hiện đại (ốp gạch/tấm nhôm, cửa nhôm kính, ban công kính, biển) cho buildingmat.js; mã `_BA.y` 6/7; `?fkit=0` mã cũ ([_docs/frenchfacade.js.md](_docs/frenchfacade.js.md)) |
| `walldetail.js` | Chi tiết ảnh nhìn gần cho tường + vỉa hè/nhựa đường (mảng texture ambientCG, lát lục giác), kính hiện đại có tấm/đố |
| `wallwear.js` | Ố bẩn, vết dán, chống lặp cho tường/mái nhà thường (2026-12-30, mặc định tắt, `?wallx=1` bật) |
| `water.js` | Mặt hồ, phản chiếu |
| `ui.js` | Giao diện (menu, chất lượng, phím, nguồn dữ liệu, gợi ý biên) |
| `selftest.js` | Bài tự kiểm tra (`?selftest=1`) |
| `placeholder.js` | Cảnh tạm khi thiếu asset |
| `style.css` | Kiểu giao diện (menu, bảng phím, gợi ý) |
| `probe.js`, `treetest.js` | Công cụ dò/xem thử (dev) |

## Liên kết
`main.js` → `assets.js` (manifest → glb) → `world.js` (va chạm) + `buildingmat.js`/`facadeatlas.js`/`neardetail.js`/`props.js`/`trees.js`/`grass.js`/`water.js` (vẽ) → `stage.js` (render + hậu kỳ); `input.js` → `player.js` (dùng `world.js`, `config.js`) → camera; `ui.js` hiển thị. Asset do `pipeline/` sinh, hợp đồng tên/thuộc tính ở `pipeline/README.md` và `docs/SPEC.md`.
- `batch.js` — TileBatcher: tile cùng nhóm 2x2 dùng chung mesh gộp theo vật liệu (xem `_docs/batch.js.md`).
