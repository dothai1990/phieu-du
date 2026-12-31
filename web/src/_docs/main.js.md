# main.js

Cập nhật: 2026-12-31 (vòng 1–4: AO, near detail, props)

Khởi động game: tạo Stage, nạp asset hoặc cảnh tạm, dựng hồ + va chạm + bồ câu, chạy vòng lặp, xử lý màn hình bắt đầu/tạm dừng và tham số debug.

## Bản đồ
- init(): sau khi nạp asset gọi `ui.setRegion(manifest.region)`; `stage.loadEnvironment(HDRI)` chạy song song với nạp asset (lỗi thì giữ trời procedural); nạp asset -> cảnh (city.glb hoặc placeholder; `prepareStatic` rồi `mergeTiles`) -> Lake (`world.setWater`, `lake.reflectionHide`) -> World.register (bỏ mesh renderOnly) -> Pigeon/Player
- Cỏ (2026-12-18): sau Lake/va chạm: `loadGroundTextures` (song song HDRI) -> `buildWetField(hồ)` -> `patchGroundMaterial` cho mọi vật liệu cỏ -> `GrassSystem.setSurfaces` (mesh cỏ không renderOnly; mesh tên `ThapRua_*`/`DenNgocSon_*` có sậy; mesh che = mọi mesh không NoCol/Tree/cỏ) -> `stage.onQuality` -> `grass.update` mỗi khung, `grass.prime` khi sẵn sàng. `?grass=0` tắt lá cỏ, `?ground=0` tắt cả shader nền lẫn lá.
- placePlayer(): (landed nhận thêm `pitch`, `dist`) vị trí đầu theo cam=landed|fly|thaprua|thehuc|street|mặc định (thehuc dùng `underName(mesh,'CauTheHuc')`)
- attractCamera()/overviewCamera(): camera menu và ảnh tổng quan (gọi `stage.adaptNear`)
- start()/pause(): chuyển trạng thái, khóa chuột
- isNoCol(mesh): mesh (hoặc node cha) có tên chứa `_NoCol` là chi tiết chỉ để vẽ (dây điện, máy lạnh, biển, cây): bị loại khỏi danh sách va chạm/BVH ở cả nhánh `colliders.glb` lẫn nhánh dùng mesh cảnh; vẫn được vẽ và gộp vào tile
- tick(): player.update + updateCamera + updateShadow + render; đo khung hình: `perfReset()` bật ring buffer 4096 mẫu (hoặc `?fps=1`), `perfRead()`

## Liên quan
- grass.js, groundmat.js, stage.js, assets.js, placeholder.js, trees.js, water.js, world.js, input.js, pigeon.js, player.js, ui.js, selftest.js, config.js, probe.js

## Được dùng bởi
- index.html

## Ghi chú
- Tham số `yaw`, `pitch` là độ. `cam=thaprua|thehuc|street` (dùng probe.js). `app.glRenderer` = tên GPU. `?tiles=0` bỏ gộp tile (so sánh hiệu năng); `app.tiles` = danh sách mesh tile.
- Nạp `trees_models.glb` -> `buildTreesFromModels`, thiếu thì `buildTrees`.

- 2026-12-18: tham số A/B hiệu năng `trees=0`, `refl=0`, `shadow=0`, `dpr=<n>`; `perfRead().spikes` = khung >50 ms kèm CPU (cập nhật/cỏ/vẽ) và số program, dùng săn giật. Công cụ: `web/tools/ab.sh`, `profile_eval.js`, `cpu_eval.js`.

- 2026-12-18 (đợt hiệu năng): `warmUp()` cuối init(): thanh tải "Đang chuẩn bị cảnh", camera về chỗ xuất phát, `grass.prime`, `renderer.compileAsync`, 2 khung vẽ với frustumCulled=false + mọi mesh cây bật (`treeGroup.userData.warm`). `?warm=0` bỏ. `lake.reflectionHide` thêm *_NoCol + mesh nhỏ; `lake.reflectionHooks` nhận hook cây. Tick gọi `stage.adaptDpr` khi đang chơi. `perfRead().spikes` thêm `tex`, `geo`, `calls`.

**2026-12-18 (D23)**: sau `prepareStatic(city)` gọi `patchBuildingMaterials(city, stage)` (buildingmat.js), trước `mergeTiles`.

- 2026-12-18 (vòng 1–4): sau khối cỏ gọi `patchRoads(scenery)` (đường nhựa trung tính) rồi `setupAO(scenery)` (AO bake, phải sau mọi vá vật liệu), rồi dựng `NearDetail` (near_detail.glb) và `RoofProps` (props.glb + roofprops.json) vào `stage.scene` (KHÔNG vào `scenery`: không va chạm; đưa vào `lake.reflectionHide`), `stage.onQuality` đặt tầm nhìn; `tick` gọi `near.update/roofProps.update(camera)` sau cỏ; `warmUp` bật hết ô/chunk một lần. Cờ URL: `near=0`, `props=0`, `bao=0`, `wx=`, `aok/aod/aog`. `app.near`, `app.roofProps`, `app.ao`.

- (2026-12-19, D27) sau tạo Player: `player.setBounds(boundsFromManifest(manifest) || hộp scenery thụt)`; trong tick `ui.setEdge(player.edgePress, now, CFG.bounds.hintHold)`.

## D19 (Cập nhật: 2026-12-21)
- Sau nạp asset: `characters = new Characters(assets)`, `charId = wantedChar()` (URL ?char= > localStorage `hoguom.char` > chimlac), `pigeon.init(await characters.get(id), fwd, CFG.chars[id])`, `player.setCharacter(id)`, `ui.setChars(...)`. Bấm nút ở menu -> nạp glb theo yêu cầu, đổi mô hình, đặt lại vị trí, lưu lựa chọn. Chỉ đổi được khi `state === 'menu'`.

## D18 `?stream=1` (Cập nhật: 2026-12-21)
- `init()`: `loadRegion` → nếu có thì `loadAssets(..., {skip: city, colliders, landmarks nếu region có})`, `loadRegionFeatures` (water: `extractWater` + scenery; landmarks), `MaterialStore` (+ `materials.glb`), `TileStream` vào nhóm `Tiles` trong `stage.scene`; sau khi đăng ký va chạm feature → `stream.prime(spawnXZ(), CFG.stream.spawnR)` (thanh tải "Đang tải khu phố"). Cỏ lấy bề mặt từ scenery + tile đang nạp lúc đó (TẠM). `onAttach/onDetach` giữ `lake.reflectionHide` (ô đất, ô xa hồ, chi tiết nhỏ). Mồi vật liệu thêm trước `warmUp(scenery, treeGroup, tileRoot)`, ẩn + `freeze()` sau. Biên bay: manifest bbox → region.bbox → hợp rect tile.
- `tick`: `stream.update(camera, player.pos, dt)` mỗi khung; nếu ô dưới chim chưa có va chạm (`!stream.isReady`) thì KHÔNG gọi `player.update` (chim đứng yên, `app.streamHeld`). Không có `?stream=1` hoặc không tìm thấy region: đường v1, không đổi. `?regionUrl=<url region.json>` (cần CORS) để thử tile giả.

## W1b
Cập nhật: 2026-12-21
- D18 W1b (`?stream=1`): `loadAssets` bỏ `trees/nearDetail/roofProps` (không tải near_detail.glb, trees.json, roofprops.json); NearDetail/RoofProps/cây dựng rỗng, `stream.layerAttach` nhận từng tile; `grassTile(tl)` đưa bề mặt tile cho cỏ; `MIRROR_TILE_R` = 350 m theo `lake.distToWater`. Selftest bật `performance.setResourceTimingBufferSize(4000)`.
- Review 2026-12-21: near của tile qua `store.adopt` + `store.finishTile` (thêm `_ao` = 1 cho mesh có vật liệu đã bọc AO, tránh tối đen); `?selftest=1&stream=1` import `streamtest.js` đầu `init()` để bộ đếm hình học GPU thấy khung đầu.

## D18 S3 (2026-12-21)
- Mặc định stream (`?stream=0` = v1). Vùng: `?region=` > `localStorage phieudu.region` > defaultRegion. `curSpawn()` (spawn của vùng, yaw radian) dùng cho xuất phát/phím R; `switchRegion(id)` lưu + nạp lại trang. Biên = `TileMaskBounds(region.tiles)`; v1 = bbox. `app.streamOn`, `app.curSpawn`, `app.switchRegion`.

## D18 S3 sửa (2026-12-21)
- Biên stream = `TileMaskBounds(tiles, tile, inset, clip)` với `clip` từ `region.bbox`/`region.origin` (xem bounds.js.md). `stream.onAttach` ẩn khỏi gương hồ cả mesh đơn `Ground_Base*` của tile (pipeline sắp xuất `Ground_Base_<tx>_<tz>` trong city.glb tile; hiện chỉ có `Ground_Base` trong features/water.glb) — mesh này không khớp regex gộp `^(Bldg|Ground)_<số>_<số>` nên ở lại `tl.other`, được vẽ + va chạm như mesh đơn; không cần đổi chỗ khác.
Cập nhật: 2026-12-21 — `?batch=N` đặt `CFG.stream.batch`; `cam=street` ở stream xuất phát (94,-294) (= chỗ pickStreet của v1); mirror rule cho mesh nhóm của batch.js (`mirrorRule`, `tl.gone`).

- 2026-12-23 (D31): `app.gi` (= `giU.uGI.value`: gain, tiếp giáp, cao, mức vỉa hè) + `app.giColor()` để chỉnh nảy nắng nướng sẵn lúc chạy (web/src/gi.js).

## D29 màn chọn nơi (Cập nhật: 2026-12-23)
- Import `chooseStart, skipStart, wireWhereLink` từ `startscreen.js`. Ngay trước `init()` (top-level await): `wireWhereLink()`; nếu `!skipStart(params)` thì chờ `chooseStart(params)` → có id thì `params.set('region', id)` + lưu `phieudu.region` (`REGION_KEY`), rồi `init()` nạp vùng đó như cũ. `?autostart/?selftest/?region=/?regionUrl=/?stream=0` bỏ qua màn này.

## Chi phí shader (2026-12-24, đang làm)
- `warmUp()`: `passScene(stage.composer)` gom vật liệu của các pass hậu kỳ đang bật (trường, FullScreenQuad, mảng như blur của bloom) vào 1 cảnh tạm → `compileAsync` song song với cảnh chính (trước đây các shader này biên dịch chặn ở khung đầu). `?warmfx=0` = như cũ (A/B).
- `shaderProbe(r, t0)` (chỉ khi `?glsldebug`): ghi chương trình nào được dựng ở pha nào (compile / render0 / render1), `?glsldebug=2` chặn sau mỗi link để đo ms từng chương trình (chạy nối tiếp). Kết quả `window.__shaderStats`; đo bằng `web/_shots/shadercost/run.sh` + `table.py`.

**2026-12-24 (xe máy + kính + cây ship): **nối xe máy: `import { Bikes }`, biến `bikes`, lớp stream `bikes` (`?bikes=0` tắt), tạo `new Bikes(assets.bikes)` sau roofProps (scene, setQuality, ẩn khỏi gương hồ), `layerAttach` gọi `bikes.addTile` (đếm `tl.counts.bikes`), `onDetach` gọi `removeTile`, warm và `update(camera)`, `app.bikes`.

## LOD công trình (2026-12-25)
- `landmarkLods(root, dist)`: gọi trên cảnh landmarks.glb TRƯỚC `prepareStatic`. Mỗi cặp con `<Node>_LOD0` / `<Node>_LOD1` → một `THREE.LOD` tên `<Node>_LOD` (LOD1 từ `dist` m, mặc định 180, thử bằng `?lmlod=<m>`; trễ 5 %). Mesh LOD1 có `userData.renderOnly` → không vào va chạm (`world.collect` lọc) và không mọc cỏ (`grassGather`); LOD0 luôn là lưới va chạm kể cả khi đang ẩn. Glb cũ không có tên `_LOD` → không đổi gì. Số cặp: `app.landmarkLods`.
- Nguồn tên: `pipeline/landmarks/build_landmarks.py` `make_lod` — qua: tên node `<Node>_LOD0/_LOD1`.

## Landmark chỉ vẽ khi ô có mặt (2026-12-28)
- `init()`: ngay sau khối `stream.onAttach/onDetach` (trước `stream.prime`) gọi `app.lmCull = installLandmarkCull(landmarks, stream)` (landmarkcull.js). `?lmcull=0` tắt (so sánh A/B). `?stream=0` (v1): `stream` null, không gọi, landmark luôn hiện.
- `landmarkLods()` không đổi.

## Tên địa điểm + bộ ảnh + chống Ctrl+W (D32, 2026-12-29)
- Nối bằng `data/work/places_1228/patch_main.py` (7 chỗ): import `Places`/`Gallery`/`LeaveGuard`; `places.load(region)` sau khi có player; `pause()` đóng bộ ảnh + xoá tên; `places.onChange -> gallery.setNear`; mở bộ ảnh = nhả con trỏ, đóng = khoá lại khi đang bay; `onLockLost` không dừng game khi bộ ảnh đang mở; phím P (chỉ khi `state === play`) mở, F toàn màn hình; vòng khung: chim đứng yên khi `gallery.open`, `places.update(x, z)` khi bay.
- `app.places`, `app.gallery` cho kiểm thử (`data/work/places_1228/test/gal_open.js`).

## 2026-12-29
- Sau `player.setBounds(b)`: `if (clip) stage.setRegionEdge(clip)` (sương rìa vùng + váy đất, xem stage.js.md).

## 2026-12-30 (perfweb)
- Đồ trên mái (`?stream=1`): sau `roofProps.setQuality(q)` đặt `roofProps.far = CFG.quality[q].propsFar` (Cao 300; `?propfar=0` = 400 của props.js).
- 2026-12-30 (main, t1230): landmarks get patchLandmarkGlass (?lmglass=0 = old) and quantizeVertexColors (baked weathering COLOR_0 Float32 -> Uint8 normalized, ?vcq=0 = keep Float32).

## 2026-12-31 maxperf
- Sau khối `app.glRenderer`: `?prof=1` → `import('./prof.js')` rồi `installProf(app)` (bảng đo tải). Không cờ thì không nạp gì.
- 2026-12-31 main: World.collect bỏ mesh InstancedBufferGeometry (mẫu cây/cỏ ở gốc tọa độ thành va chạm vô hình giữa hồ — flybot tìm ra, Opus xác nhận). Bak: data/work/t1231_flybot/bak/main.js.before_treefix.
