# stream.js

Cập nhật: 2026-12-23

Bộ tải ô (D18, `?stream=1`): nạp/gỡ tile 200 m theo `regions/<id>/region.json` (hợp đồng: `pipeline/README.md` "Hợp đồng D18 tile"). Chỉ đọc `files.city` của tile; `near/props/trees` của tile CHƯA đọc (W1b).

## Bản đồ
- `TileStream({renderer, parent, world, store, regionInfo, quality})`: mỗi tile có `rect` (chủ sở hữu, dùng để ghim ô dưới chân) và `box` = `aabb` (hộp thật, dùng cho khoảng cách/ưu tiên). Tile không có `files.city` bị bỏ qua.
- `_plan` (mỗi `CFG.stream.planMs`): `d = min(khoảng cách camera, khoảng cách điểm chim + vận tốc × lookAhead)`; `score = d·(1 − viewBias·cos hướng nhìn)`; ô dưới chim = ghim (score −1, không bao giờ gỡ); ô trong `collideR` quanh CHIM (`needCol`) xếp trước; cộng dồn `gpu` theo thứ tự ưu tiên, cắt ở ngân sách (`want`: trong `range` và trong ngân sách; `keep`: trong `range × hysteresis` và ≤ 115 % ngân sách).
- `_fetchMore`: ≤ `concurrent` `loadAsync` cùng lúc (Draco worker). Tải xong mà không còn ai cần thì bỏ. Từ 2026-12-30: ô ngoài vòng va chạm chỉ được tải khi `gpuHeld + gpu <= budget` (xem cuối file).
- `_attachGen` (generator, `_runAttach` chạy trong `attachMs`/khung, mỗi khung hoàn tất ≤ 1 tile): `prepareStatic` → `mergeTileSteps` (assets.js, tham số `sink`; `tl.draw` = mesh nhóm mà tile góp vào, `tl.gone` = {dead, alive} khi gỡ; thay vật liệu bằng kho dùng chung, gộp theo vật liệu) → (batch.js) mỗi nhóm đã gộp của tile được NỐI vào mesh chung của nhóm 2x2 tile (400 m, `CFG.stream.batch`, `?batch=1` = như cũ mỗi tile một mesh) → vật liệu mesh còn lại → `store.finishTile` (AO) → thêm vào `parent` → `onAttach(tile)`.
- `_runCol`: BVH từng mesh (`world.addMesh`, ≥ 1 mesh/khung, thêm trong `bvhMs`) chỉ cho ô `needCol`; ô ra khỏi `collideR + collideHyst` → `world.removeTile` (mesh va chạm giữ lại, BVH bỏ).
- Gỡ: ô không còn `keep` sau `unloadDelay` giây → `unload` = `onDetach`, `world.removeTile`, `removeFromParent`, `disposeTree` (geometry + BVH; vật liệu/texture dùng chung KHÔNG dispose).
- `prime(x,z,radius,camera,onProgress)`: màn tải — không giới hạn thời gian/khung, chờ city + (va chạm nếu `needCol`) quanh điểm xuất phát.
- `isReady(x,z)` (ô có thật thì phải attached + va chạm xong; ô lỗi/ngoài vùng coi như sẵn sàng), `whenReady`, `idle()`, `info()`, `log` (mỗi tile: ms attach, bước dài nhất, BVH ms), `stats.maxStepMs/maxBvhMs`.

## Liên quan
assets.js (`createGltfLoader`, `mergeTileSteps`, `disposeTree`, `loadRegion`), materials.js, world.js (`addMesh/removeTile`), config.js `CFG.stream`, main.js (tạo, `update` mỗi khung, giữ chim khi ô dưới chân chưa sẵn sàng), streamtest.js.

## Được dùng bởi
main.js, streamtest.js.

## Tạm thời (W1a)
Near detail, đồ mái, cây, cỏ vẫn là phần toàn cục của v1 (xem web/README.md "D18 streaming (W1a)").

## W1b
Cập nhật: 2026-12-21
- D18 W1b: tile đọc thêm `near.glb` / `props.json` / `trees.json` (tùy `layers`), tải song song với city; lớp lỗi chỉ cảnh báo. `tl.extra` -> `layerAttach(tl)` (generator, chạy trong lát attach, trước khi `state='attached'`) rồi `onAttach`; `onDetach` giải phóng near/props/cây/cỏ của tile. `gpu` cộng gpu của near. `tl.counts` = số near/props/trees đã gắn.

## D18 S3 (2026-12-21)
- Ngân sách/LRU: `tl.lastWant`, `keep` = want hoặc trong tầm x hysteresis (không còn cắt cum*1,15); quá ngân sách thì gỡ tile ngoài `want` theo lastWant (tile đã tới hạn gỡ trước). `setBudgetMB`, `gpuHeld()`, `stats.evicted/peakGpuMB`. Ngân sách theo `CFG.stream.budgetMB` (phone/low/high/max).

## Sửa khựng khi vào ô mới (Cập nhật: 2026-12-23)
- `_attachGen` gọi `batcher.attachSteps` (batch.js): mỗi bước ≤ 1 mesh ô hoặc 32k đỉnh, có nhãn (`prep`, `group`, `alloc`, `grow`, `copy`, `commit`, `other`, rồi `near`/`props`/`trees`/`grass` của main.js layerAttach).
- `_unloadDue` chờ khi đang có job attach (job giữ chỗ trong buffer nhóm).
- `stream.prof = []` ghi từng lát attach / mỗi BVH `{t, k, key, l, ms, tris}` (công cụ `tools/attachprof.js`); `null` = tắt (mặc định).
- `?attach=v0` (chỉ để so A/B): đường cũ `mergeTileSteps` + `batcher.add` + BVH SAH; đặt `CFG.stream.attachV0`.

**Cập nhật: 2026-12-23 (sửa theo Opus review)**: `_runAttach`: bọc `gen.next()` bằng try/catch; lỗi giữa chừng → `batcher.removeTile`, tile sang `error`, xóa job (không kẹt ở `attaching`).

**2026-12-24 (xe máy + kính + cây ship): **lớp mới `bikes` (mặc định bật): `urls.bikes`, tải `bikes.json` cùng ô, `tl.extra.bikes`, nhãn bước attach thêm "bikes".

Cập nhật: 2026-12-30 — NHƯỜNG CHỖ TRƯỚC RỒI MỚI TẢI: `_plan` cộng cả `gpu` của hàng chờ vào `held` khi xét gỡ ô (gỡ ô ngoài `want` trước khi ô mới tới), `_fetchMore` dừng ở ô không còn vừa ngân sách (ô ghim / `needCol` luôn tải). Trước đó 3 ô tải song song + gỡ phải chờ attach làm đỉnh vượt ngân sách tới ~63 MB (432,6 MB > 370 x 1,15) sau khi ô phố cổ nặng thêm. Không kẹt: tổng `want` vừa ngân sách nên thứ đang chiếm chỗ luôn gỡ được.

## 2026-12-30 ẩn chi tiết xa (perfweb)
- `_cullDetail` (mỗi `planMs`): mesh `*_NoCol` của ô (mỗi cái 1 lượt vẽ) ẩn khi xa máy ảnh hơn `CFG.stream.detailFar[q]` (300 / 420 m). `?detfar=0` = luôn vẽ.
- 2026-12-30 (main): _cullDetail hides a *_NoCol mesh only after its first draw (onAfterRender flag), so geometry uploads as before; fixes stream-no-leak 'Detail_* +2' from the perf round.
