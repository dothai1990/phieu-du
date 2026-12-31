# streamtest.js

Cập nhật: 2026-12-21

Nhóm selftest cho `?stream=1` (gọi từ selftest.js). `streamPrepare`: đặt `collideR` rất lớn để mọi tile có va chạm → các bài cũ thấy thế giới như v1; ghi chương trình shader trước/sau. `streamChecks` (cuối): `stream-spawn-ready` (ô dưới chim có city + va chạm + mặt đất trước khung đầu), `stream-no-new-programs-load-all`, `stream-teleport-ground` (6 điểm cách 200 m: ô sẵn sàng + có đất; ghi lại chim bị giữ), `stream-no-new-programs` (bỏ qua `MirrorShader` = gương hồ), `stream-unloads-far`, `stream-no-leak` (geometry/texture/va chạm về mức gốc ±5 % sau đi–về), `stream-attach-steps` (bước attach/BVH dài nhất), `stream-budget`.
Chưa có (W2): `bound-mask`, `region-picker`, `near-lookup`.

## W1b
Cập nhật: 2026-12-21
- D18 W1b: thêm `w1b-no-global-files`, `w1b-counts-per-tile`, `w1b-totals-vs-v1` (so với số đếm trong `assets/trees.json` + `assets/roofprops.json` v1, tải lúc chạy, không còn số cứng; cây 1012 / đồ mái 13861 / ô near 234), `w1b-near-lookup`, `w1b-detach-clears-layers`, `w1b-no-hitch-crossing-tiles` (bay thật 9 s, khung < 100 ms). `stream-no-leak` bỏ chunk cỏ khỏi số hình học, ngưỡng 8 %.
- Review 2026-12-21: `stream-no-leak` về lại ngưỡng 5 %. Module vá `BufferGeometry.addEventListener/dispose` để biết hình học nào đã lên GPU (`_gpuGeo`, main.js import sớm khi `?selftest=1&stream=1`). Số hình học bỏ thêm ô near đã lên GPU (`nearUp`: ô near chỉ upload khi vẽ ≤ 155 m và giữ tới khi tile gỡ → phụ thuộc đường bay, không phải rò). Thêm điều kiện: số hình học đã upload mà không còn trong scene (rò thật, `orphan`) không tăng giữa 2 lần ghé; info in bảng chênh lệch theo chủ (`geoOwners`).

## D18 S3 (2026-12-21)
- Thêm `stream-teleport` (600 m, đất <= 5 s, tile ngoài tầm đã gỡ), `near-lookup` (255 khi hiện, 0 sau gỡ), `budget` (ngân sách thu nhỏ, vòng cần còn nguyên, có gỡ LRU), `bound-mask` (mặt nạ chữ L tự dựng, góc lõm), `region-picker`; `stream-spawn-ready` kiểm cả near.

## S3 sửa selftest (2026-12-21)
- `stream-no-leak`: mốc đầu lấy ở điểm xuất phát SAU khi đi từ góc xa (700,-700) (cùng đường với chuyến về), nên cùng tập tile; tile ở rìa tầm có thể lệch 1 do thời điểm nên số hình học kỳ vọng = gốc + (lệch số tile) x trung bình mỗi tile; chênh số tile <= 2; luật rò thật giữ nguyên (texture, va chạm, hình học upload rời scene không tăng, ±5 %).
- 2026-12-28 `stream-no-leak` ĐÃ SỬA (không phải rò): phần tăng base -> back là TẢI LÊN MỘT LẦN: LOD0/LOD1 của landmark (ThapRua +27, ChuaLyTrieu +8, Nha48HangNgang +8 ... vì landmark chỉ được vẽ/tải lên khi chuyến đi lướt qua), ô near (NearTile_*, đã trừ khỏi số đếm bằng nearUp) và xe đạp (phần dùng chung, không dispose theo tile). Số đếm đo được: geometries 656 -> 739 -> 739 (Thấp), 676 -> 758 -> 758 (Cao); chuyến thứ 2 tới góc xa rồi về không tăng gì (plateau), rò thật thì tăng mỗi chuyến. Check mới: (1) lần đầu chỉ cho tăng ở owner `*_LOD<n>` / `Bikes` / `NearTile_*`, owner khác tăng = đỏ; (2) thêm 1 chuyến góc xa + về rồi so `back2` với `back` (hình học ±5 % theo số tile, texture, va chạm, hình học upload rời scene không tăng). Không nạp trước LOD0 landmark ở main.js: ~26 MB hình học LOD0 (504 mesh) luôn nằm GPU + phải bỏ cull landmark lúc warm-up, đắt hơn lợi ích. Còn 42 hình học 'orphan' không đổi từ đầu (base = back = back2): hằng số, không tăng; chưa tra nguồn.
- `stream-no-new-programs`: so chương trình bằng `progId` (bỏ token `uv` của chương trình `depth`: vật liệu độ sâu bóng dùng chung của three chỉ đọc `.map` khi dựng lại chương trình, nên cùng shader có/không `uv` tùy mesh nào gặp trước; không đổi mã). `app.__newProg` ghi mesh/vật liệu đang vẽ khi số chương trình tăng (hiện trong dòng info 'made by').
- `bound-mask`: sửa kỳ vọng (`dFar` = 100 - inset; hình chữ nhật bao 90 m > góc lõm + 50).


Cập nhật: 2026-12-22 — `w1b-totals-vs-v1` lấy tổng v1 từ chính trees.json / roofprops.json (dựng lại BH5 đổi props 13848 -> 13861, số cứng cũ làm bài đỏ giả).

- 2026-12-23 (agent sửa hồi quy): `streamPrepare` chờ nạp đủ 72 tile tối đa 180 s (trước 60 s): máy bận (agent khác chạy Python/Blender) thì code 35e97f6 cũng chỉ kịp 65/72 trong 60 s → w1b-counts/totals rớt giả. Điều kiện kiểm giữ nguyên; info `w1b-counts-per-tile` in thêm thời gian chờ (`__streamPrepMs`).

Cập nhật: 2026-12-24 — `w1b-totals-vs-v1`: tile nay dựng theo tile (cây hàng phố D31, ô near chỉ có clutter, chủ theo tile) còn v1 vẫn dựng kiểu cũ, nên số stream phải BẰNG tổng region.json (trees/props/near), còn v1 chỉ là chặn hợp lý: props lệch ≤ 3 %, cây ≥ 90 % v1, ô near ≥ 234.

Cập nhật: 2026-12-28 — `streamChecks` đặt lại `stream.stats.peakGpuMB` sau lần nạp đủ 72 tile (collideR 1e5 cố ý vượt ngân sách; 72 tile nay = 548 MB > 370 x 1.15), để `budget` / `stream-budget` chỉ xét phần chạy sau đó. `regionPickerCheck` bấm nút vùng thật: nó từng kích hoạt `backToStart('manage')` (lỗi startscreen.js), xem data/work/selftest_1228/README.md.

Cập nhật: 2026-12-30 — `w1b-totals-vs-v1`: số ô near của v1 đọc từ `assets/near_detail.glb` (hàm `glbSceneNodes`, chỉ đọc khối JSON) thay số cứng 234; cận dưới `>= 0,97 x v1` (một ô 100 m có thể chỉ chứa mớ dây của 1 cột, cột dời qua ranh là ô mất: ô -8_-7). `stream-teleport`: cú nhảy này dùng tầm phone (450 m) rồi trả lại 700 m; ở 700 m ô duy nhất ra ngoài tầm là ô góc xa, chỉ được nạp khi may mắn còn vừa ngân sách byte.
