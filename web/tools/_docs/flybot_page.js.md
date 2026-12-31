# flybot_page.js (tools)

Cập nhật: 2026-12-31

Phần chạy TRONG trang của bot bay kiểm. `flybot.mjs` nạp bằng `import('/tools/flybot_page.js')`, gọi `init(cfg)` một lần rồi `tile(spec)` từng ô. Không sửa mã game: tắt vòng lặp của game (`setAnimationLoop(null)`), tự gọi `player.update` / `stream.update` / `stage.render`.

## Các phép kiểm (kind trong report)
| kind | cách kiểm | ngưỡng chính |
|---|---|---|
| `ghost-collider` | mesh va chạm có `InstancedBufferGeometry` (vẽ ở chỗ khác chỗ va chạm) + bay thử vào; sau đó gỡ khỏi `world` để không làm nhiễu phép khác | một lần mỗi lượt nạp |
| `no-collider-by-design`, `road-under-building`, `facade-in-road` | xếp lại từ pass-through / object-in-road, xem [flybot_kinds.mjs.md](flybot_kinds.mjs.md) | |
| `tunnel` / `pass-through` | đẩy chim (đi bộ 1,1 m; bay 3,2 m và 8-16 m) vào tường dọc đường + landmark (8 hướng), bằng chính `player.js`; đường đi cắt qua mặt nhìn thấy | sâu > 0,3 m, không nằm ngang, "đặc" (≥ 3/4 tia lệch ±0,4 m trúng cùng độ sâu: bỏ dây, mép mái) |
| `invisible-wall` | đẩy bị chặn sớm > 1,5 m mà không tia nào thấy gì phía trước | không tính sát biên bay |
| `bird-inside` / `camera-inside` | 9 tia hai mặt trên mesh va chạm, đếm mặt sau | ≥ 7/9 |
| `roof-fall-through` | bổ nhào từ 2,5 m trên mái | chìm > 0,25 m, mái "đặc" |
| `object-in-road` | quét tam giác (va chạm + không va chạm) trong lòng đường, lưới 0,5 m, chỉ ô mà mặt đất vẽ ra là asphalt | cao 0,4-3,0 m; lùi 0,55 m khỏi bó vỉa; ≥ 3 ô lưới hoặc cao ≥ 1,2 m |
| `tree-in-road`, `bike-in-road`, `floating`, `object-in-wall` | từ `trees/bikes/props.json` của ô | cây sâu > 0,4 m, xe > 0,8 m; nổi > 0,3 / 0,22 / 0,35 m (cây / xe / đồ mái) |
| `ground-hole` | vẽ trực giao nhìn từ trên với vật liệu đè, nền hồng; ≥ 6 px (0,2 m/px) còn hồng = hở | bỏ sky, viền sương, instanced |
| `collision-hole` | lưới tia 2 m: không có va chạm nào và không phải nước | |
| `tile-missing`, `black-frame`, `console-error` | ô không gắn được; ảnh tối/đơn sắc (mean < 8, std < 3, >60 % đen) | |
| hiệu năng (`perf`) | mỗi ô: 2 góc phố (nhanh: 1), 1 góc mái 30 m, 1 góc cao 120 m; chờ stream yên rồi đo khoảng cách giữa các khung (rAF), lệnh vẽ, tam giác | |

Mỗi lỗi nặng nhất của ô (≤ 8, nhanh 6; tối đa 2 mỗi loại trước) được chụp: camera tự chọn hướng thoáng, vòng hồng đánh dấu.

## Bản đồ
- `init`, `ghostCheck`; khung: `frame`, `settle`; hình học: `gatherVisual`, `ray`, `insideTest`; đường: `roadEdge`, `roadPoints`, `groundHit`.
- Kiểm: `push`/`judgePush`/`testSurface`, `wallTests`, `landmarkTests`, `roofTests`, `carriagewayScan`, `placedScan`, `holeScan`, `perfPoint`/`waypoints`; ảnh: `viewFrom`, `issueShot`, `snapshot`; `tile`.

## Cạm bẫy
- BVH tạm cho mesh không va chạm phải dựng `indirect: true` (giữ nguyên index / drawRange).
- `push`: gặp mesh `_NoCol` thì ghi riêng (`soft`) rồi dò tiếp trên lưới va chạm, để chi tiết không va chạm không che mất một lần xuyên thật phía sau.
- `tl.cols` (mesh ô `Bldg_`, `Ground_` ẩn) là bản hình học đúng; mesh gộp 2x2 của `batch.js` có chỗ trống, không quét.
- Mặt đất lấy riêng từ mesh Ground/Embankment (tia từ trên trúng mái, cây).

## Dùng
- `web/src`: `world.js`, `config.js` (import), `window.__app` (`main.js`).
