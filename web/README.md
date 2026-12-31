# web/ — game Phiêu Du (three.js, không cần build)

Bồ câu bay/đi dạo khu Hồ Gươm. Chạy bằng server tĩnh, three.js để sẵn trong `vendor/` (không gọi CDN).

## Cách chạy
```
D:/Users/thaidv/AppData/Local/qwen-code/node/node.exe D:/Users/thaidv/ho-guom-3d/web/serve.mjs [cổng]
```
Mở `http://127.0.0.1:8765/` (cổng mặc định 8765; nếu bận, server tự thử cổng kế tiếp và in địa chỉ).
Tham số URL (debug):
- `fakebuild=1` (D29) màn chọn nơi dùng dữ liệu mẫu + việc dựng giả (thử giao diện không cần CLI thật).
- `autostart=1` bỏ qua màn hình bắt đầu (cả màn chọn nơi D29; `selftest`, `region=`, `regionUrl=`, `stream=0` cũng bỏ qua màn chọn nơi); `q=low|high|max` chất lượng (xem mục "Mức Tối đa"); `selftest=1` tự kiểm; `fps=1` ghi fps vào tiêu đề (và giữ mẫu khung hình cho `perfRead`); `pigeonFwd=+z|-z`; `tiles=0` không gộp mesh thành phố thành tile (để so sánh hiệu năng).
- Cỏ (2026-12-18): `grass=0` tắt lá cỏ 3D, `ground=0` tắt cả shader nền cỏ lẫn lá (so sánh trước/sau, đo fps). `cam=landed` nhận thêm `pitch`, `dist` (camera sát đất: `dist=0.9`).
- Nhà thật hơn (2026-12-18): `wx=0|1.5` độ làm cũ, `bao=0` tắt AO bake, `aok=&aod=&aog=` AO (ambient, phần nắng, gamma), `near=0` tắt hình 3D gần, `props=0` tắt đồ mái.
- Chỉnh ánh sáng/ảnh (2026-12-18): `tm=aces|agx|neutral`, `exp=<số>` độ phơi sáng, `ao=0|1`, `post=0` (bỏ chuỗi hậu kỳ), `cfg=sunIntensity:3.5,grade.warm:0.5` ghi đè số trong `CFG` (xem `config.js`).
- `cam=overview` (camera cố định nhìn hồ; chỉnh bằng `ox,oy,oz` vị trí, `lx,ly,lz` điểm nhìn), `cam=fly`, `cam=landed`, `cam=thaprua` (bay cạnh tháp, `dx` = cách bao xa, mặc định 10 m), `cam=thehuc` (đứng trên mặt cầu, nhìn về phía tây), `cam=street` (tự tìm đường ven hồ, chim cách mặt tiền `wall` = 6 m).
- `x,y,z` mét; **`yaw`, `pitch` là độ**. yaw 0 = quay mặt về bắc, dương = quay sang trái (tây), 90 = tây, -90 = đông. pitch dương = nhìn lên, âm = nhìn xuống (mặc định -7 ở `cam=fly`). `dist` = khoảng cách camera (m).
Chụp màn hình + gom lỗi console: `node tools/shot.mjs "<url>" _shots/x.png [--selftest] [--frames=N] [--measure=5] [--eval=@tệp.js] [--soft]` (`--eval` chạy một đoạn JS trong trang và in kết quả). Mặc định dùng GPU của máy (in tên GPU); `--soft` ép SwiftShader; `--measure=5` in thời gian khung hình trung bình, p95, lớn nhất trong 5 giây (không giới hạn vsync).

## Định dạng asset (đọc bởi `src/assets.js`)
Mọi file đều tùy chọn; thiếu file nào thì game dùng cảnh tạm (placeholder). Thư mục: `web/assets/`. Hệ tọa độ: mét, +X đông, +Y lên, −Z bắc, gốc = tâm hồ, mặt nước y = −0.6.

### manifest.json
```json
{
  "version": 1,
  "origin": {"lat": 21.0288, "lon": 105.8525},
  "bbox": {"south": 21.0215, "west": 105.8455, "north": 21.0355, "east": 105.8585},
  "files": {"city": {"file": "city.glb"}, "landmarks": {"file": "landmarks.glb"}, "pigeon": {"file": "pigeon.glb"},
            "trees": {"file": "trees.json"}, "treeModels": {"file": "trees_models.glb"},
            "nearDetail": {"file": "near_detail.glb"}, "props": {"file": "props.glb"}, "roofProps": {"file": "roofprops.json"}},
  "pigeon_forward": "-z",
  "attribution": ["© OpenStreetMap contributors (ODbL)", "Esri World Imagery", "Poly Haven, ambientCG (CC0)"]
}
```
- `files`: object theo vai trò (khóa `city|landmarks|pigeon|colliders|trees|treeModels`; giá trị là tên file hoặc `{file}`) hoặc mảng tên file (vai trò đoán theo tên). File được liệt kê thì nạp đúng tên. **Vai trò không được liệt kê** (hoặc không có manifest/`files`) vẫn dò tên mặc định (`city.glb`, `landmarks.glb`, `pigeon.glb`, `colliders.glb`, `trees.json`, `trees_models.glb`) bằng yêu cầu HEAD; file không có thì bỏ qua (Chrome vẫn in 1 dòng 404 cho file tùy chọn không tồn tại, vd `colliders.glb`).
- `region`: tùy chọn, chuỗi hiện dưới tên game ở màn hình bắt đầu (mặc định "Hà Nội · Hồ Gươm").
- `attribution`: mảng chuỗi, hoặc mảng `{text|name|title, license, url}`. Hiện trong bảng "Nguồn dữ liệu". Game luôn thêm dòng OpenStreetMap nếu thiếu.
- `pigeon_forward`: tùy chọn, mặc định `-z` (đúng hợp đồng: chim quay mặt về −Z).
- Chỉ các trường trên được đọc; trường khác bị bỏ qua.

### city.glb
- Mesh tên `Water` (hoặc bắt đầu bằng `Water`): chỉ lấy **hình dạng mặt hồ** (x,z), game thay vật liệu nước + phản chiếu; cao độ lấy từ y trung bình của mesh. Mesh này bị gỡ khỏi cảnh nên không va chạm.
- Mọi mesh khác (đất, đường, nhà `Bldg_<ô>`) vừa hiển thị vừa là vật cản (BVH). **Ngoại lệ**: mesh (hoặc node cha) có tên chứa `_NoCol` (dây điện, máy lạnh, biển hiệu, cây ban công, chi tiết nhỏ) chỉ để vẽ: không vào BVH, vẫn được gộp vào tile nếu tên là `Bldg_/Ground_<ix>_<iz>...`. Khi nạp, game gộp mesh ô 100 m `Bldg_*`/`Ground_*` thành tile ~300 m theo vật liệu để vẽ (`BldgTile_*`, `GroundTile_*`); mesh ô gốc ẩn nhưng vẫn là vật cản. Mặt đất cần mặt trên quay lên (+Y) và phải có triangle liên tục; mặt đi được = pháp tuyến hướng lên (>≈57°).
- Mesh bắt đầu bằng `Tree` (vd `TreeInstances_*`) vẽ bình thường, **không** va chạm. Đổ bóng: mesh `Bldg_*`, `Tree*`; các mesh khác chỉ nhận bóng.
- Nén meshopt / Draco / KTX2 đều được đọc.

### landmarks.glb
Node gốc `ThapRua`, `CauTheHuc`, `DenNgocSon`, `ThapBut` đã ở vị trí thế giới; game chỉ `add` vào cảnh. Tất cả mesh trong đó đổ bóng và là vật cản. Mesh có tên chứa `Collider` (vd `CauTheHuc_DeckCollider`, tấm sàn liền che khe ván) **ẩn** nhưng vẫn là vật cản.

### colliders.glb (tùy chọn)
Nếu có: chỉ mesh trong file này là vật cản (không hiển thị); nếu không có: dùng chính mesh city + landmarks.

### pigeon.glb
- Gốc ở chân, thân quay mặt về −Z, đơn vị mét (dài ~0.33 m). Kích thước vô lý (>3 m hoặc <2 cm) bị tự thu về ~0.4 m.
- Animation tên `Idle`, `Walk`, `Flap`, `Glide`, `Land` (chấp nhận tiền tố `Armature|` và hậu tố `.001`, không phân biệt hoa thường). `Land` chạy 1 lần. Thiếu clip nào thì dùng clip gần nhất (Glide→Flap, Land/Walk→Idle).
- Skinned mesh được tắt frustum culling.

### trees.json + trees_models.glb + trees/ (2026-12-18, thư viện cây theo loài)
Cây, tọa độ mét theo hợp đồng (x = đông, z = −bắc), không va chạm.
```json
{"trees": [{"x": 12.5, "z": -40.2, "y": 0.0, "h": 9.0, "r": 2.8, "s": "lieu", "v": 1, "yaw": 2.1}]}
```
- `s` = id loài (`lieu locvung si sau xacu phuong bang sua banglang`), `v` = biến thể của loài đó (0..n-1), `yaw` = xoay quanh +Y (rad; lộc vừng/liễu đã xoay nghiêng về phía nước), `h` = chiều cao thật (m), co giãn = `h / H` của biến thể, `y` = cao độ gốc, `r` = bán kính tán (chỉ cho cây dựng tạm). Dạng cũ `{x,z,h,r,v}` (không có `s`) vẫn đọc được: loài chọn theo chỉ số.
- `trees_models.glb`: node `<loài>_v<k>`, mỗi node 2 primitive (`..._bark` vật liệu `M_bark_<loài>`, `..._leaf` vật liệu `M_leaf`); thuộc tính: POSITION, NORMAL (int8), TEXCOORD_0, COLOR_0 (đỉnh = tint·AO, 200 = 1.0), `_WIND` (lắc cành, rung lá, pha, rủ). Texture + số đo nằm ở `assets/trees/` (`lib.json`, `leaf_atlas.png`, `bark_<loài>.jpg` + `_n.jpg`). Dựng bằng `python pipeline/treegen.py`.
- `trees.js`: mỗi frame chọn LOD cho từng cây trên CPU (cắt tầm nhìn, `?tlod0=` khoảng chuyển LOD, mặc định ~52–90 m theo cỡ cây, `?tfar=` 1300 m), ghi vào 1 buffer instance cho mỗi biến thể: LOD0 = mesh đầy đủ (đổ bóng, gió trong shader), LOD1 = impostor 8 hướng bake lúc tải (`treeimp.js`: màu + pháp tuyến, sáng theo đèn cảnh), chuyển bằng dither trong dải ±2,5 m (`?tband=`; 2026-12-22: trước là ±7 m + mid-LOD dùng sai luật dither nên tán bị đốm như rây, đã sửa ở `treemat.js`; liễu: thân cao hơn, rèm lá chừa chỗ cho thân, màu vỏ xám nâu theo `albedo` ở `treegen.py`). `buildTreesFromModels(list, gltf, {renderer})` trả `group.userData.whenReady` (main.js chờ, 1 dòng) và `userData.stats`. Thiếu thư viện: cây dựng tạm. Nhấp nháy cây/nhà khi camera đứng yên (2026-12-22): do `stage.render()` để cảnh vào hai buffer composer xen kẽ (AO+output+AA = 3 pass đổi buffer) trong khi GTAO chỉ đọc depth của `renderTarget2`; đã cân lại buffer mỗi khung (`?parity=0` = cũ), đo bằng `tools/flick.js` (Thấp 11,8 % -> 0,27 %, Cao 9,9 % -> 0,28 % điểm ảnh đổi/khung).

## Điều khiển (2026-12-19, SPEC D26, thay D20)
- Không bấm gì: chim đứng yên (trên đất) hoặc lơ lửng giữ độ cao (trên không, vỗ cánh, nhấp nhô nhẹ). Không tự bay tới.
- W tiến, S lùi (chậm), A/D đi ngang (không quay đầu, nghiêng cánh nhẹ), chéo chuẩn hóa; Space bay lên/cất cánh; Shift hoặc X hạ xuống. Đi bộ dùng cùng phím.
- Chuột (khóa con trỏ, không bấm) = xoay hướng chim, camera luôn ở sau lưng. Giữ chuột trái = nhìn quanh (chim giữ hướng và chuyển động); thả ra thì camera quay về sau lưng trong 0,8 s (ease-out). Cuộn = gần, xa. R, H, Esc như cũ. P xem ảnh nơi đang đứng, F toàn màn hình (D32). Tham số: `CFG.fly` (fwd/back/strafe/levelPitch/bob), `CFG.walk.strafe`, `CFG.lookReturn` trong `src/config.js`.
- Mã: `src/input.js` (nút chuột trái giữ), `src/player.js` (chuyển động + camera), bảng phím trong `index.html`. Kiểm: `?autostart=1&selftest=1&q=low` (có nhóm kiểm D26).

## Ánh sáng nướng sẵn (D31, 2026-12-23)
- `src/gi.js` + `setupAO` (buildingmat.js): đọc `_gi` (nảy 1 lần của nắng, pipeline/gi.py) cộng vào ánh gián tiếp, và tối chân tường (tiếp giáp). Bật ở mọi mức. `?gi=0` tắt, `?gik=` gain (1,6), `?gic=` tiếp giáp (0,35); live `app.gi`. Near tile giờ cũng có `_ao/_gi`. Hợp đồng: pipeline/README.md mục "Ánh sáng nướng sẵn (D31, 2026-12-23)". batch.js/assets.js: bản va chạm nên bỏ cả `_gi` (chưa sửa, file không thuộc agent này).

## So ảnh thật (2026-12-24)
Đặt camera đúng chỗ 7 ảnh Commons (CC0 / CC BY-SA) quanh hồ, Hàng Bài, Nhà Hát Lớn, phố cổ tây; chụp Cao/Tối đa và ghép "ảnh thật | game". Công cụ: `tools/photomatch_refs.py` (tìm/tải ảnh, `data/raw/photo_refs/refs.json`), `tools/photomatch.mjs` (camera tay + biến thể màu trên uniform, không sửa file), `tools/photomatch_compose.py` (ghép + số liệu theo vùng), `_shots/photomatch/run.sh <variants.json> <outdir> high max`. Nguồn, cách làm, kết quả: `docs/research/photomatch.md`. Lưu ý: số chỉnh màu nằm ở `src/config.js` (`CFG.look`, `CFG.autoExposure`, sương), không ở look.js/stage.js. 2026-12-24 13:30: đã chỉnh màu theo ảnh (điểm đen, tương phản, bỏ ám vàng; `CFG.look`, `fogDensity` 0.0008), kiểm `tools/photomatch_site.py` cho chỗ đặt camera, 10 khoảng cách lớn nhất xếp hạng trong `docs/research/photomatch.md`.

## Bóng cây (2026-12-24)
- Triệu chứng: Cao/Tối đa, nắng thấp (250°/18°), hàng cây Đinh Tiên Hoàng như không đổ bóng dài qua đường.
- Đã đo (ảnh `_shots/treeshadow4/`): cây CÓ đổ bóng và độ sâu đúng. Độ sâu cây trên bản đồ ~410 m, mặt đường ~421 m (`smramp=380,480`, khớp tính tay); phóng 10 lần giữa bản đồ: tán phủ kín, không lỗ. Bật/tắt bóng cây (`?treeshadowdbg=off`): cả mặt đường tối đi đều (đường 100→77, vỉa hè 69→52 theo độ sáng ảnh). Đổi ngưỡng alpha lượt bóng (`?treeshcut=0.12`) không đổi gì.
- Nguyên nhân thật: (1) nắng 18° làm bóng dài ~3 lần chiều cao cây (30–45 m) > bề rộng đường, nên cả đường nằm trọn trong bóng, không có vệt sáng tạo hình; (2) bóng nhạt vì trên mặt phẳng nắng thấp chỉ còn 3,4×sin18° ≈ 1,05, còn ánh trời (env 2,0 + hemi 0,25) và ánh nướng `_gi` (gi.js, không biết có cây) vẫn chiếu đủ dưới tán. Không phải lỗi độ sâu shader cây.
- "Bóng chim rõ" trên đường thực ra là vệt SÁNG: chỗ chim nằm trên bản đồ bóng, bóng cây bị mất. Chưa rõ vì sao (pigeon.js không thuộc đợt này), cần kiểm riêng.
- Hướng sửa (chưa làm, cần anh chọn): tăng nắng/giảm ánh trời cho nắng thấp (`config.js`), hoặc làm tối ánh trời + `_gi` dưới tán cây (che trời theo tán).
- Cờ soi: `?shadowmapdbg=1|N`, `&smramp=lo,hi`, `&smbox=x,z[,h]`, `&smov=0` (xem `src/_docs/shadowdbg.js.md`), `?treeshadowdbg=1|off` (trees.js), `?treeshcut=` (treemat.js). Script: `data/work/treeshadow2/run.sh`, `sun0.js` (tắt nắng để đo mức bóng).
## Trời, phơi sáng, mặt hồ (2026-12-24)
- Trời sát chân trời trắng: trời DaySkyHDRI067B vốn mờ (b/r tuyến tính 1,42 ở chân trời), nhân 2.6 → sau ACES ~0,9, rồi grade (wb [1.11,1.06,1.085] > 1 + warm) cắt trắng, ngả hồng (ảnh trước: 243,236,234). Phơi sáng tự động dao động 0,6–1,42 (gốc 0,97) làm nặng thêm. Đo: `data/work/rebuild_1224/exr_profile.mjs <exr> [k]`, `sky_sim.py`.
- Sửa: `skyBackgroundIntensity` 2.6→1.8, `skySaturation` 1.35, `skyTint` [0.94,1,1.07] (stage.js `patchSky`, chỉ sửa shader nền trời, ánh sáng env giữ nguyên; `?skyfix=0` = trời cũ). Grade giữ nguyên.
- maxfx.js: màu tia nắng lấy theo `CFG.sunColor` (trước cố định cam (1,0.86,0.62) cho nắng 18°).
- Hồ Cao/Tối đa (water.js): waterColor 0x3b4d33→0x52634a, uBody 0.6→0.95, trần phản chiếu uRefMax 0.6, distortion 0.11→0.06, size 20→12 (gợn dài, êm), rip 0.28..1.05→0.22..0.75; config water high blur 2.2→4 detail 0.3→0.12, max blur 3.2→8 detail 0.5→0.2. Thấp giữ nguyên. Hồ nhận bóng giữ (`?lakeshadow=0`).
- Kiểm: `sh web/_shots/light_1224/run.sh <tag> [q]` (7 góc ảnh thật + góc phố x128 z40), `after.sh <tag> high low max` (thêm A/B bóng chim), ghép `python web/tools/photomatch_compose.py web/_shots/light_1224/raw web/_shots/light_1224/cmp before <tag>`. photomatch.mjs: chờ Chrome 120 s, biến thể có thể kèm `js`.
- CHƯA: ảnh sau + số liệu; bóng chim (vệt sáng) chưa sửa — kiểm tra chế độ bóng PCF dùng so sánh độ sâu phần cứng nên chim không thể đẩy độ sâu xa hơn; nghi lượt render lồng (gương hồ gọi renderer.render → vẽ lại bản đồ bóng giữa lượt chính) hoặc chỗ khác; bộ A/B `bird_variants.json`.
- Vòng 2 (ảnh after 3 mức): trời hết hồng/trắng gần mặt trời nhưng chân trời vẫn nhạt (b/r sRGB 1,00–1,04, ảnh thật 1,03–1,37); lakeN vùng xa mặt trời xanh đậm quá (b/r 2,09) → bão hòa theo sắc độ (`skySatFade`). Hồ sau: sáng hơn nhưng ngả ô-liu/nâu, vẫn thấy mây phản chiếu, gợn dài (size 12). A/B chim ở nắng 39°: bóng chim trên bóng cây vẫn TỐI, không ra vệt sáng, tắt hồ không đổi → lượt gương hồ không phải nguyên nhân. Đang chờ: ảnh tune/ (trời s1/s2 × hồ l1/l2) và bird18 (nắng 18° như lúc thấy lỗi).
- Vòng 3 (2026-12-25): trời thêm lớp mù `CFG.skyHaze` (stage.js patchSky, `?haze=0` tắt) — giá trị đầu, đang so 4 bộ `web/_shots/light_1224/sky/` (h0 không mù, ha mặc định, hb sáng hơn, hc tối hơn), đo `python web/_shots/light_1224/skystats.py web/_shots/light_1224/sky high h0 ha hb hc`: lakeN b/r 1,74→1,29–1,40, các góc gần nắng không đổi (241–250) → chỗ cháy không do texel trời sát chân trời (nghi sương mù/bloom/phơi sáng tự động/dải đo cao hơn 25°). Hồ chốt bộ l2: waterColor 0x6a7a68, uBody 1.1, uRefMax 0.35, uTint (0.66,0.76,0.6), size 20. Vệt sáng chim: KHÔNG tái hiện (khóa chim ở phố x128 z40 nắng 18°, và chơi thật cam=street nắng 18° `birdfly.sh`); ở ảnh khóa, vùng đường gần camera sáng vì nằm NGOÀI hộp bóng (hộp bám người chơi, photomatch đặt camera xa người chơi) — không phải lỗi game. Ảnh gốc st_high_box chụp kèm ?shadowmapdbg; chưa rõ cơ chế (PCF không thể làm sáng khi thêm vật che).
- Vòng 3 chốt (main 2026-12-25): skyHaze amount 0.85, màu (0.76, 0.79, 0.82); hồ uRefMax 0.45, uTint (0.62, 0.76, 0.72). Ảnh after + selftest: `sh web/_shots/light_1224/final.sh` (log final.log). Vệt sáng dưới chim: chưa tái hiện được khi chơi thật (ảnh gốc chụp kèm `?shadowmapdbg`, có thể là lỗi của bản debug); để mở.

## Phố trong bóng: bọc ánh sáng nướng cho lưới nhóm (2026-12-25)
- **Gốc lỗi phố tối và xanh trong bóng:** lưới nhóm của ô (mặt đất Ground_* gộp ở batch.js, và nhóm Bldg_*) dùng vật liệu chưa được bọc `_ao`/`_gi`. Vì vậy chỗ bóng chỉ nhận ánh trời xanh, và app.gi / app.ao không tác dụng.
- **Đã sửa:** `buildingmat.wrapAO` + materials.js `shared()` bọc các vật liệu này; batch.js bù thuộc tính còn thiếu.
- **Ánh dội phố:** `streetBounce` gain 0,25 (groundmat.js).
- **Công tắc:** `?gwrap=0`, `?bwrap=0`, `?sb=0`.
- **Kết quả đo ở ô mới, tắt phơi sáng tự động:**
  - đường hangbai: 52,5 / b/r 1,36 → 53 / 1,10 (ảnh thật 59 / 1,21);
  - tường Tràng Tiền (nhà kem, trong bóng): độ bão hoà 0,11 → 0,18.
- Ở độ sáng cố định, cảnh tối hơn và ấm hơn; phơi sáng tự động bù lại.
- **Lớp bẩn tường** (`uWx`): từ 2026-12-28 mặc định 0,5. Ở mức 1, tường kem bị kéo về xám. Tường Tràng Tiền có độ bão hoà 0,18 → 0,27. `?wx=1` = bản cũ.
- **Chi tiết:** `_shots/light_1225/README.md`. Bản cũ ở `data/work/light_1225/live_bak_1700/`.

## Tên địa điểm + ảnh thật, Ctrl+W (D32, 2026-12-28)
- **Tên nơi:** chim lại gần một địa điểm (bán kính = cỡ nhà + 40 m, nhớ thêm 15 % khi rời) thì hiện tên ở giữa trên cùng + "Xem ảnh (P)". Chỉ nơi gần nhất. Mã: `src/places.js` (dữ liệu + khoảng cách, 6 khung kiểm 1 lần), `src/gallery.js` (thông báo + bộ ảnh), `src/places.css`.
- **Bộ ảnh:** P hoặc bấm vào thông báo. Đang mở thì game dừng (chim giữ nguyên, không nhận phím bay). Trái/phải = mũi tên, A/D, nút ‹ ›, vuốt; Esc, P, "Đóng" hoặc bấm nền = đóng, bay tiếp. Ghi công nhỏ "Ảnh: tác giả · giấy phép". Ảnh chỉ tải khi mở.
- **Dữ liệu:** `assets/places/places.json` + `assets/places/<id>/NN.webp` (≤ 1280 px, `01` = ảnh ngoài, còn lại ảnh trong; ≤ 10 ảnh). Chỉ ảnh Wikimedia Commons giấy phép CC0 / CC BY / CC BY-SA. Dựng bằng `python pipeline/places/fetch_place_photos.py --region ha-noi` (danh sách `data/raw/landmarks/<vùng>/places_list.json`; xem `pipeline/places/_docs/fetch_place_photos.py.md`). Nơi có `skip` trong danh sách vẫn hiện tên nhưng chưa có ảnh (ảnh ngoài chưa đúng). Hồ Gươm 2026-12-29: 22 nơi có tên, 19 nơi có ảnh (45 ảnh, ảnh ngoài chọn tay bằng mắt: `exterior` / `int_drop` trong danh sách); chưa có: Hilton Opera, Chùa Bà Đá, Đài Tiếng nói. Ship / kiểm lại: `data/work/places_1228/README.md` (`ship.py`, `test/run_gal.sh`). Ảnh ngoài có `cam` (toạ độ, hướng máy ảnh nếu Commons có) để so mô hình với ảnh.
- **Ctrl+W (`src/leaveguard.js`):** đang bay mà đóng tab thì trình duyệt hỏi "Rời trang?". Toàn màn hình (phím F) trên Chromium: khoá phím W (Keyboard Lock) để Ctrl+W tới trang và bị bỏ qua; Esc không đổi.
- Bảng phím (`index.html`): thêm P "Xem ảnh", F "Toàn màn hình". Kiểm: `?autostart=1&stream=1&q=low`, đặt chim bằng `__app.player.spawn({x,y,z,yaw})`, mở bằng `__app.gallery.show()`.

## Liên kết
- `index.html` nạp `src/main.js` (importmap trỏ `vendor/`), `src/style.css`.
- `main.js` ghép: `stage.js` (renderer, trời, đèn) · `assets.js` (nạp manifest + glb) · `placeholder.js` (cảnh tạm) · `probe.js` · `trees.js` · `water.js` (mặt hồ) · `world.js` (va chạm BVH) · `pigeon.js` (mô hình + hoạt ảnh) · `player.js` (bay/đi + camera) · `input.js` · `ui.js` · `selftest.js` (`?selftest=1`).
- `world.js` đọc mesh từ cảnh do `main.js` gom; `player.js` hỏi `world.js` (collideSphere, raycast, groundBelow); `water.js` đưa mesh mặt hồ cho `world.js` để biết "dưới có nước".
- Asset do pipeline (`../pipeline`) sinh vào `assets/`; hợp đồng ở `../docs/SPEC.md`.

## Tệp
| Tệp | Việc |
|---|---|
| `index.html`, `src/style.css` | Khung trang, màn hình bắt đầu/tạm dừng, bảng phím, nguồn dữ liệu |
| `src/startscreen.js`, `src/startscreen.css` | Màn "Bạn muốn đến đâu?" (D29): nơi đã dựng theo thành phố, tìm nơi mới, dựng + tiến độ ([_docs/startscreen.js.md](src/_docs/startscreen.js.md)) |
| `src/neardetail.js` | Hình 3D thật (ban công, chuồng cọp...) quanh camera từ `near_detail.glb` (2026-12-18) |
| `src/props.js` | Đồ trên mái instancing từ `props.glb` + `roofprops.json` (2026-12-18) |
| `src/main.js` | Khởi động, vòng lặp, tham số debug |
| `src/config.js` | Hằng số (tốc độ, độ cao tối đa, chất lượng, hướng nắng) |
| `src/stage.js` | Renderer, ACES, HDRI bầu trời, nắng, sương mù ngả ấm theo nắng, chuỗi hậu kỳ (AO, bloom, chỉnh màu, FXAA/SMAA), bóng đổ bám người chơi, chất lượng Thấp/Cao |
| `src/nearfx.js`, `src/contactshadow.js`, `src/taa.js` | Bóng tiếp xúc + TAA cho Cao/Tối đa, lắp vào chuỗi hậu kỳ (mục "Nhìn gần không giả") |
| `src/water.js` | Mặt hồ phẳng lặng: Thấp = vật liệu thường + phản chiếu bầu trời; Cao = Water (phản chiếu cảnh, bỏ tile đất/xa khỏi pass phản chiếu) |
| `src/world.js` | BVH, đẩy cầu ra khỏi mesh, raycast, mặt đất bên dưới (5 tia quanh chân), test "đang trên mặt hồ" |
| `src/player.js` | Mô hình bay/đi, hạ cánh, cất cánh, camera cần lò xo |
| `src/pigeon.js` | Nạp pigeon.glb hoặc chim tạm, crossfade hoạt ảnh |
| `src/assets.js` | Nạp manifest/glb/trees.json, đóng băng mesh tĩnh, gộp mesh thành phố thành tile vẽ (`mergeTiles`), tách mặt hồ |
| `src/placeholder.js` | Hồ oval, đường vòng, nhà hộp, đảo + tháp, cầu, cây |
| `src/grass.js`, `src/groundmat.js` | Cỏ: lá cỏ 3D instancing theo lớp khoảng cách + shader nền cỏ (xem mục "Cỏ") |
| `src/trees.js`, `treemat.js`, `treeimp.js`, `treetest.js` | Cây theo loài: LOD CPU, vật liệu + gió, impostor bake; `treetest.html` = trang xem thử (`?sp=lieu&from=&to=&cx=&cy=&cz=&tx=&ty=&tz=`) |
| `src/input.js`, `src/ui.js`, `src/selftest.js`, `src/probe.js` | Phím/chuột, giao diện, tự kiểm, hàm dò mặt phẳng (dùng chung cho tự kiểm và camera debug) |
| `serve.mjs`, `tools/shot.mjs` | Server tĩnh; chụp màn hình bằng Chrome headless |
| `vendor/` | three 0.187.0 (kèm postprocessing, EXRLoader), three-mesh-bvh 0.10.1 (xem `vendor/VERSIONS.md`) |
| `assets/ground/` | Texture nền cỏ CC0 ambientCG (Grass004/001/003, Ground037) + `ground.json`; sinh bởi `pipeline/fetch_textures.py` |
| `assets/env/DaySkyHDRI063B_2K.exr` | HDRI bầu trời 2K, ambientCG, CC0 (nguồn: `vendor/VERSIONS.md`) |

## Ghi chú kỹ thuật (2026-12-17)
- Hiệu năng: mesh thành phố gộp tile (~300 draw thay vì ~2000), cây chia ô 200 m để culling, `q=high` = DPR 1.25, phản chiếu 512 px, pass phản chiếu bỏ tile đất và tile xa hồ.
- Độ sâu: near plane thích ứng theo độ cao camera (0,06 m sát đất -> tối đa 0,8 m trên cao) và lớp phủ đất (cỏ/vỉa hè/đường) có polygonOffset để không nhấp nháy trên Ground_Base.
- Va chạm: đi bộ dùng 5 tia quanh chân (ván cầu có khe); lao xuống hồ được kẹp ở mặt nước trong từng bước con; camera cần lò xo dừng cách tường 0,1 m, sát tường quá thì nâng lên trên đầu chim.

## Ánh sáng và hình ảnh (2026-12-18, SPEC D14)
- Chuỗi vẽ (một `EffectComposer`, target half-float có depth texture): cảnh -> GTAO (AO màn hình, đọc depth của chính lần vẽ cảnh, không vẽ lại) -> bloom (chỉ Cao, ngưỡng cao nên chỉ trời/mặt trời/phản chiếu mạnh mới lóe) -> OutputPass (ACES + sRGB + chỉnh màu ấm vùng sáng, vignette nhẹ) -> FXAA (Thấp) / SMAA (Cao).
- Chất lượng: Thấp = AO nửa độ phân giải, FXAA, không bloom, DPR 1, bóng 1024. Cao = AO đủ, SMAA, bloom, DPR 1.25, bóng 2048, hồ phản chiếu.
- Ánh sáng: nắng định hướng (hướng/độ cao trong `config.js`, độ cao 18 khớp mặt trời trong HDRI) + HDRI làm ánh sáng nền/phản xạ (`envIntensity` 1.15; mặt trời trong HDRI bị cắt ở bản dùng làm ánh sáng để không tính nắng hai lần) + đèn bán cầu rất nhẹ. Trời nhìn thấy = chính HDRI xoay cho mặt trời trùng hướng nắng. HDRI lỗi/thiếu thì quay về trời procedural.
- Sương mù: hàm mũ bình phương, màu = màu chân trời HDRI, ngả ấm về phía mặt trời (patch shader chunk trong `stage.js`).
- Vật liệu: `tameMaterial` (assets.js) đặt sàn độ nhám 0.55 và bỏ ánh kim cho vật liệu không phải kim loại.
- Bóng: PCF + `shadow.radius` 2.5, hộp bóng ~34 m quanh chim khi ở sát đất, to dần theo độ cao.
- Tone map: so ACES với AgX (`?tm=agx`): AgX phẳng, nhạt màu; chọn ACES.
- Ảnh so sánh trước/sau: `_shots/light/before_*.png` và `after_*.png`.

## Mức Tối đa (2026-12-18, SPEC D22)

> 2026-12-31 maxperf (máy 3070 vẫn nặng): trần ảnh vẽ ~1440p (`maxPixels`), tỉ lệ vẽ động giữ ~16,7 ms (`dynres`, thay cho hạ DPR > 33 ms), tầng CSM xa vẽ thưa [1,2,2,4] + tầng gần 2048, AO 0,75 / 12 mẫu, bóng tiếp xúc 0,75, tia nắng 24 mẫu, gương 1024 cách khung, không cỏ trong gương. `?maxperf=0` = toàn bộ số cũ; từng cờ: xem `web/src/_docs/config.js.md` (2026-12-31). Đo tải: `?prof=1` (`web/src/prof.js`). Bảng dưới là số gốc D22.
Mức thứ ba cho máy mạnh ("Tối đa" trong menu, `?q=max`, lựa chọn được nhớ trong `localStorage` `hoguom.quality`). Ưu tiên chân thật; mục tiêu tham chiếu >= 60 fps ở 1440p trên GPU cỡ RTX 3070 (chưa đo được, máy dev chỉ có iGPU Intel: chạy không lỗi là đạt). Thấp/Cao không đổi. Mọi núm nằm ở `CFG.quality.max` trong `src/config.js` (sửa file rồi tải lại; `?cfg=` chỉ với được số một cấp nên không dùng cho khối này). Cờ URL để so sánh/tắt từng phần: `csm=0`, `godrays=0`, `dof=1`, `hfog=0`, `ao=0`, `post=0`, `adapt=0` (tắt hạ DPR tự động), `dpr=`.

| Nhóm | Núm (`CFG.quality.max.`) | Mặc định | Việc |
|---|---|---|---|
| Độ phân giải | `pixelRatio` | 2 (= DPR thiết bị, tối đa 2) | Hạ tự động còn 1 / 0,85 nếu trung bình > 33 ms (như Cao) |
| | `anisotropy` | 16 | Mọi texture trong vật liệu của cảnh |
| | `hires` | true | HDRI 4K + nền cỏ 2K (xem dưới); thiếu file thì lùi về bản thường |
| AO | `ao.{on,scale,samples,pdRings}` | 1 / 16 / 3 | GTAO đủ độ phân giải, 16 mẫu + lọc Poisson 3 vòng (khử nhiễu) |
| | `ao.radius`, `ao.intensity` | 0,45 / 1,25 | Bóng tiếp xúc: bán kính nhỏ, đậm hơn Cao (0,55 / 1,0) |
| Khử răng cưa | `aa` | `smaa` | Không có TAA: TAA của three chỉ tích lũy khi camera đứng yên, bay là ra bóng ma |
| Bloom | `bloom`, `bloomStrength` | true / 0,09 | Nhẹ hơn Cao (0,12) |
| Bóng nắng | `shadowSize` | 4096 | Mỗi tầng một bản đồ |
| | `csm.{on,cascades,maxFar,mode,margin,bias,normalBias,radius,fade}` | 3 tầng, 1400 m, practical | Bóng nhiều tầng (three CSM) bám camera: tầng gần nét ~vài cm, tầng xa phủ cả mặt hồ. Đèn nắng đơn của Thấp/Cao tắt khi bật CSM. `radius` = độ mềm PCF |
| Khí quyển | `hfog.{on,base,boost,scaleH,y0}` | 0,78 / 1,9 / 38 m / -0,6 | Sương theo độ cao: mật độ x`base` mọi nơi, cộng `boost` x exp(-(y-y0)/scaleH) sát mặt đất/mặt hồ (trên cao trong hơn). Màu sương = màu chân trời HDRI (như cũ) |
| | `godrays.{on,scale,samples,intensity,density,decay,threshold,clamp}` | nửa độ phân giải, 40 mẫu, 0,55 | Tia sáng xuyên tán cây/nhà khi nhìn về phía nắng (xạ tuyến mờ trên màn hình, `intensity` là mức cộng, `threshold`/`clamp` chọn phần trời đủ sáng) |
| | `dof.{on,focus,range,strength}` | TẮT (6 m, 5 m, 5 px) | Độ sâu trường ảnh; bật bằng `dof.on` hoặc `?dof=1` |
| Mặt hồ | `waterRes` | 1536 | Độ phân giải gương (Cao: 512) |
| | `water.blur` | 3,2 px | Làm mờ gương theo độ nhám (12 mẫu, rộng dần theo khoảng cách) |
| | `water.detail` | 0,5 | Lớp gợn mịn thêm (ô ~1,5 m) |
| | `water.trees`, `water.grass` | true | Cây gần có mesh LOD0 thật trong gương (xa: impostor), cỏ vẽ trong gương |
| Cỏ | `grass.density`, `grass.range` | x2, x1,5 | Mật độ lá (khoảng cách tuft / căn 2) và tầm các lớp; chia chunk giữ nguyên |
| Cây | `trees.lod0` | x1,5 | Khoảng LOD0 / mid |
| | `trees.far` | x1,35 | Tầm vẽ tối đa (1300 m -> 1755 m) |
| | `trees.translucency` | 0,55 | Lá xuyên sáng khi nhìn ngược nắng (phát xạ ấm, không xét bóng) |
| | `trees.impostorShadow` | true | Impostor cũng đổ bóng (bóng từ nhiều cây hơn) |

Tệp hi-res (tùy chọn, tải bằng `python pipeline/fetch_hires.py`, bản gốc ở `data/raw/hires/`, LFS): `assets/env/DaySkyHDRI063B_4K.exr` (14,7 MB; cùng bầu trời với bản 2K nên ánh sáng giữ nguyên), `assets/ground_hi/{grass_a,grass_b,grass_dry,dirt,grass_a_nor}.jpg` (2K, 8,9 MB tổng). Nguồn ambientCG, CC0 (xem `vendor/VERSIONS.md`). Bắt đầu bằng `q=max` thì nạp thẳng bản hi-res; đổi từ menu giữa chừng thì nạp lại sau vài giây (đổi về Thấp/Cao nạp lại bản thường).

Lưu ý khi đổi mức giữa chừng: các chương trình shader mới được biên dịch ở khung đầu tiên (giật một nhịp); bắt đầu bằng `q=max` thì bước làm nóng trước menu đã biên dịch sẵn.
Mã: `src/maxfx.js` (tia sáng, DOF, CSM, anisotropy), `stage.js` (ghép), `water.js`, `trees.js`/`treemat.js` (cây), `grass.js`, `groundmat.js`.

## Shader nhà vùng xa (2026-12-18, SPEC D23)
- `src/buildingmat.js` vá hai vật liệu `M_bfacade` (mặt tiền/tường) và `M_broof` (mái) của `city.glb` bằng `onBeforeCompile`; không dùng texture, cửa sổ/cửa chớp/chuồng cọp/cửa cuốn/biển/ngói/tôn/vết ố đều vẽ bằng toán theo thuộc tính đỉnh. Hợp đồng: `uv` = mét (u dọc tường, v = độ cao; glTF xuất `1 - v` nên vertex shader đảo lại), `COLOR_0` = màu tường/mái, `_ba` = (seed, kiểu + 8×loại tường, cao tầng), `_bl` = dài tường (GLB giữ tên `_BA`/`_BL`, GLTFLoader hạ chữ thường).
- Kiểu nhà: 0 nhà ống (tầng trệt cửa hàng + biển), 1 nhà cũ, 2 Pháp (ocher, cửa cao, chớp xanh, gờ, mái ngói), 3 hiện đại (dải kính), 4 tập thể. Chi tiết tan thành màu trung bình theo `fwidth(uv)` nên xa không nhấp nháy. Bảng màu còn "kẹo" hơn phố cổ thật (vòng sau: giảm bão hòa/ố bẩn, AO hẻm, ban công/chuồng cọp 3D gần, đồ mái).
- Chất lượng: `stage.onQuality` đặt `uBQ` (0 thấp: không chuồng cọp/đồ phơi/chữ biển/lá sách; 1 cao; 2 tối đa).
- Ảnh trước/sau: `_shots/bldg/{before,after}_*.png`; so với ảnh thật: `data/preview/bldg_cmp_1.png` (phố cổ), `bldg_cmp_2.png` (phố Pháp).

## Cỏ (2026-12-18)
Vấn đề: "cỏ quanh Tháp Rùa nhựa quá" = ảnh cỏ lặp đều + vài thẻ sậy cứng + vật liệu hơi bóng. Làm lại hai tầng, không đụng hình học Tháp Rùa:
- **Nền** (`src/groundmat.js`): mọi vật liệu có tên chứa "grass" được vá shader: màu theo toạ độ thế giới (xanh / xanh sẫm / khô / đất rêu, mảng theo nhiễu 2 tỉ lệ), 1 bản texture thứ hai xoay + phóng to để hết lặp, dải ẩm tối quanh mép hồ (trường khoảng cách dựng từ mặt hồ lúc nạp), normal chi tiết, độ nhám 1 và phản xạ nhân 0,15. Không cần dựng lại city.glb.
- **Lá cỏ** (`src/grass.js`): bụi cỏ instancing (4–8 lá, 3 tam giác/lá), 4 lớp: lawn gần (0–12 m, cao 6–16 cm), giữa (4–31 m), xa (16–66 m), và sậy/cỏ cao 45–100 cm chỉ trên đảo Tháp Rùa + Ngọc Sơn (dày sát mép, cụm rải trong đảo, sát chân tháp). Ô chia theo lưới thế giới, dựng dần quanh camera (3 ms/khung), điểm rải lấy từ chính tam giác cỏ (bỏ chỗ có đường/vỉa hè/bệ tháp che), màu xanh/vàng-xanh/vài lá khô, gió ở vertex shader, mờ dần theo khoảng cách, nhận bóng + AO, không va chạm. Chất lượng Thấp: mật độ ~1/2, tầm nhìn x0,8. GTAO bỏ nhóm cỏ khỏi lần vẽ pháp tuyến (`stage.grassRoot`), phản chiếu hồ không vẽ cỏ.
- Chỉnh nhanh: màu/độ bóng nền ở `GROUND.uniforms` (groundmat.js); mật độ/độ cao/tầm nhìn ở `LAYERS` (grass.js). Ảnh trước/sau: `_shots/grass/before_*.png`, `a2_*.png`; so với ảnh thật: `data/preview/grass_cmp_1.png`.

## Hiệu năng (2026-12-18, đợt tối ưu)
- Cây: 3 mức LOD (LOD0 -> mid -> impostor, `treemid.js`), phản chiếu hồ vẽ cây bằng impostor + ẩn cỏ/chi tiết `_NoCol`/vật nhỏ, AO Cao 0,6 độ phân giải x 8 mẫu, warm-up trước menu (thanh "Đang chuẩn bị cảnh"), DPR thích ứng ở Cao (1,25 -> 1 -> 0,85).
- Cờ URL mới: `warm=0` (bỏ warm-up), `adapt=0` (tắt DPR thích ứng; `dpr=<n>` cũng tắt), `tmid=0.5` (mid bắt đầu ở tỉ lệ này của r0), `tmidtris=8000` (1e9 = bỏ mid), `trefl=650` (tầm cây trong phản chiếu, m). Cờ A/B cũ: `trees=0 refl=0 ao=0 post=0 grass=0 shadow=0`.
- Đo: `sh tools/matrix.sh <cổng> 2` (xem `tools/README.md (mục "Đo hiệu năng")`); đo SAU 4 s chờ vì vài giây đầu vẫn còn khựng 50-150 ms (driver).
- Bảng trước → sau (iGPU Intel, 1600×900, máy rảnh, `shot.mjs --measure=5` ngay sau khi sẵn sàng; phiên chính đo 2026-12-18; selftest PASS):

| Góc | Thấp trước | Thấp sau (avg ms / max ms) | Cao trước | Cao sau (avg ms / max ms) |
|---|---|---|---|---|
| overview | 79 | 70 (14,3 / 270) | 34 | 41,7 (23,9 / 61) |
| street | 72 | 87 (11,5 / 440) | 45 | 53,2 (18,8 / 277) |
| thaprua | 57 | 74,5 (13,4 / 271) | 28,6 | 41,1 (24,4 / 122) |
| thehuc | 37,5 | 84,3 (11,9 / 76) | 23 | 41,9 (23,9 / 87) |

- Đạt mục tiêu fps (Thấp ≥ 45, Cao ≥ 30) ở cả 8 ô. CÒN: khựng 120–440 ms trong vài giây đầu sau khi sẵn sàng (số texture/geometry/program không đổi lúc khựng → nghi driver); chưa đạt maxMs < 60.


## Nhà thật hơn: làm cũ, AO, chi tiết gần, đồ mái (2026-12-18)
- `buildingmat.js`: màu giảm bão hòa + ố bẩn theo kiểu nhà (phố cổ nặng nhất), mái tôn đỏ gỉ/xanh, bê tông xám; xem `src/_docs/buildingmat.js.md`.
- Thuộc tính đỉnh `_AO` (pipeline) -> `setupAO`: nhân vào ánh sáng gián tiếp + một phần nắng; mesh/vật liệu không có thì bỏ qua.
- `near_detail.glb` (`Near_<ix>_<iz>_NoCol`/ô 100 m): hiện khi tâm ô cách camera < 110/150/200 m (thấp/cao/tối đa), không va chạm, không vào gương hồ; ban công/chuồng cọp vẽ phẳng mờ dần trong 85–120 m.
- `props.glb` + `roofprops.json`: instancing theo chunk 200 m, ẩn xa hơn 280/400/550 m, đổ bóng chỉ < 110 m.
- Vai trò manifest mới: `nearDetail`, `props`, `roofProps` (thiếu thì bỏ qua).

## Nối dữ liệu thật realism 1–4 (2026-12-18)
Cập nhật: 2026-12-18
- Đã chạy trên city.glb 17,7 MB / near_detail.glb / props.glb thật: `_ao` `_el` `_ba` (mái có độ cũ ở `.z`) đọc đúng, selftest low + high pass. Chi tiết shader: `src/_docs/buildingmat.js.md` mục "Dữ liệu thật vòng realism".
- Vẽ phẳng (chuồng cọp, ban công, máy lạnh) tắt theo ô near-detail đang vẽ (texture lưới R8), không còn theo khoảng cách chung; bóng của near-detail chỉ trong 55/75/110 m (thấp/cao/tối đa).
- AO có sàn (`?aof=0.22`), mái cũ/mới khác nhau, vữa bong tróc kéo dọc (hết kiểu rằn ri), cửa hàng tầng trệt có cửa cuốn gân / quầy hàng, kính nhà hiện đại đều.
- Ảnh: `_shots/real4/r1_*` (trước chỉnh), `r2_*`, `r3_*` (sau chỉnh).

## Cửa ảnh thật (2026-12-18, SPEC D24 bước B)
- `src/facadeatlas.js` nạp `assets/facade_atlas/` (albedo 2k Thấp / 4k Cao+Tối đa, normal từ Cao, `meta.json`); `buildingmat.js` vẽ cửa sổ/cửa đi/cửa hàng ảnh ở vùng xa, `M_facadeAtlas` của near-detail dùng chung atlas. Kích thước cửa theo số đo thật (ống <= 1,4x2,0 m, Pháp <= 1,3x2,6 m), không theo tỉ lệ ảnh.
- QUY TẮC "2 chỗ lấy mẫu": shader chỉ được lấy mẫu atlas ở CUỐI `facade()` (2 chỗ: ô A = cửa sổ/panel, ô B = ban công); các nhánh chỉ ghi tham số. Lấy mẫu rải 8 chỗ làm ANGLE biên dịch > 20 s -> watchdog GPU của Chrome hủy context -> màn trắng. Mỗi lần sửa shader phải đo `?glsldebug=1` (dòng `compileAsync done N ms`; hiện ~9 s ở Cao, đừng để > 10 s).
- Ban công chỉ vẽ ảnh khi atlas có >= 2 ô ban công (hiện 1 ô -> vẽ phẳng kiểu cũ). Biển cửa hàng: nền bạc màu + nét chữ mảnh, ~40% lô chỉ có dầm trơn. Đường nhựa: bỏ đường viền nhiễu (trước vẽ "ghép hình").
- Cờ debug: `?glsldebug=1` (log compile + lỗi shader), `?atcode=<bitmask>` tắt từng chỗ lấy mẫu, `?atn=0` tắt normal map, `?gr=0` tắt phản chiếu kính, `?atlas=0` về cửa vẽ thủ tục, `?nwin=0` tắt cửa near-detail.
- Màn đen khi đổi DPR lúc chạy: ĐÃ SỬA 2026-12-19 (xem mục "D24 vòng 2 web" dưới).

## D24 vòng 2 web (2026-12-19)
Cập nhật: 2026-12-19
- **Gốc lỗi DPR** (màn đen, `GL_INVALID_FRAMEBUFFER_OPERATION ... Attachments are not all the same size`): composer RT chung với depth texture. Khi `_applyDpr` đổi DPR, three đổi cỡ RT nhưng cỡ depth texture chỉ được cập nhật khi RT gắn lại; GTAO (và godrays/DOF) đọc `renderTarget2.depthTexture` trước đó nên texture cấp phát theo cỡ CŨ -> RT lệch cỡ (`checkFramebufferStatus` = 36057, chỉ ở một số lần đổi; Tối đa tình cờ không dính). Kích thước RT còn bị lẻ (1366 x 0,7 = 956,2) nên màu/độ sâu làm tròn khác nhau. Sửa trong `stage.resize()`: composer dùng đúng số nguyên điểm ảnh (`setPixelRatio(1)` + `setSize(floor(w*dpr), floor(h*dpr))`) và đặt luôn cỡ depth texture của rt1/rt2 + `dispose()`. Kiểm: chuỗi DPR 0,85 -> 0,7 -> 1 -> 0,85 ở 1366x768 tại Thấp/Cao/Tối đa: 0 lỗi GL, mọi framebuffer COMPLETE (trước sửa: 36057 ở Thấp/Cao).
- **Atlas khử sáng**: `M_facadeAtlas` (near) và cửa vẽ ảnh ở vùng xa đều dùng `albedo_delit.jpg` (Thấp: `albedo_delit_2k.jpg`; tên lấy từ manifest `facadeAtlas.files.albedoDelit/albedoDelit2k`) và TẮT khử sáng trong shader (uniform `uATDelight` = 0). Chọn delit cho cả xa vì ảnh đã chia bỏ nắng/bóng, một bộ texture duy nhất (đỡ nhớ), cùng màu với cửa near nên không lệch ở chỗ chuyển near/xa. `?atraw=1` = cách cũ (ảnh gốc + khử sáng shader) để so A/B. meta.json v2: `cells` đọc như cũ (ô cắt sát, `glass_rect` theo ô); `swatches` hiện bỏ qua.
- `COLOR_0` của near là hệ số nhân: GLTFLoader bật `vertexColors` cho mọi vật liệu near (đã kiểm: `M_*+vc`), `color_fragment` nhân sau `map_fragment`.
- near_detail.glb mới không có NORMAL: GLTFLoader đặt `flatShading=true`; ảnh chụp Cao cho thấy mặt cửa/chớp/ban công sáng đúng, normalMap atlas (đạo hàm màn hình làm tangent) không lỗi.
- Ảnh: `_shots/d24b/` (oq30 Cao/Thấp, fr8, hẻm 4 m, cận chớp Pháp, overview Cao/Tối đa); so ảnh thật `data/preview/d24_cmp_1.png` (phố), `d24_cmp_2.png` (cửa chớp Pháp).
- fps sau D24 vòng 2 (2026-12-19, iGPU, 1600x900, `tools/matrix.sh`, near_detail.glb 26,3 MB / 2,96M tam giác): Thấp/Cao = overview 57,6 / 40,5 (DPR thích ứng tự hạ 0,85), street 77,3 / 35,0, thaprua 85,7 / 35,0, thehuc 70,6 / 46,7. Mục tiêu Thấp >= 45, Cao >= 30: ĐẠT 8/8, không cần giảm tầm near. Còn khựng max 193 ms ở street Cao (vài giây đầu).

## D25 không chữ / không dấu hiệu ngành hàng (2026-12-19)
Cập nhật: 2026-12-19
- `buildingmat.js` (dải cửa hàng vẽ bằng toán, vùng xa): biển = màu trung tính xỉn (xám be), chỉ còn vài vệt mờ loang (không giống chữ); trong cửa hàng hở bỏ hàng hóa/khối màu, nền tối chung, cửa cuốn kéo hờ (độ cao theo seed) + có nơi song xếp (cửa kéo). Không thêm lấy mẫu texture (`?glsldebug=1`: compile 6,0–6,5 s ở Cao).
- `facadeatlas.js`: loại 2 ô cửa hàng (`sf014` có nhãn dán + viền đỏ, `sf018` có biển đỏ mờ sau song) khỏi `uATM`; 7 ô còn lại xem bằng mắt: không có chữ đọc được.
- CHƯA XONG (thuộc pipeline): chữ "Trà đá", "Bánh mì", "Quần áo", hàng hóa màu và thùng màu trong ảnh phố là mesh `Detail_*_NoCol` dùng vật liệu `M_atlas` của city.glb (texture dựng ở pipeline/texgen.py) — web không sửa được điểm ảnh. Ẩn toàn bộ `M_atlas` (thử bằng eval) làm mất cả biển, hàng hóa lẫn khung cửa hàng nên không dùng; cần pipeline dựng lại atlas biển không chữ + bỏ hàng hóa.

## Kiểm cửa 3D near (2026-12-19)
- Near unit CÓ vẽ: tại cam fr8 đã đếm 23 ô Near_* đang hiện, 5 mesh M_facadeAtlas, ~33k tam giác. Ảnh xiên 40° `_shots/d24b/french_oblique_high.png` thấy chớp 3D lõm có khe sáng-tối giữa các nan, gạch lộ sau khung; debug màu `french_oblique_mag.png` (M_facadeAtlas tô tím) cho thấy đúng mesh đó. Không có z-fighting; ô sơn xa bị tắt ở tường có near unit.
- `french_close_high.png` / `alley4_high.png` trông phẳng vì tường đó KHÔNG có near unit (tô tím không phủ chỗ đó): chớp xanh ở đó là cửa vẽ shader xa. Near unit hiện chỉ có trên tường mặt phố của một phần lô (pipeline dựng ~31k cửa); tường kiểu Pháp ochre ở hẻm 4 m chưa có. flatShading + normalMap chạy đúng (không cần sửa vật liệu).

- 2026-12-19 cửa vẽ tường hông/sau: tắt cửa sổ vẽ kind 1 kiểu 0-4 tầng ≤ 3 trong ô near (cùng `?nwin=0` để so). Chi tiết `src/_docs/buildingmat.js.md`. Ảnh `_shots/d26w/`; compile 4,8 s (Cao); selftest q=low PASS.

## D27 giới hạn vùng bay (2026-12-19)
Cập nhật: 2026-12-19
- Vùng bay = manifest.bbox thụt 60 m (x -667..563, z -682..748). Biên mềm cả bay lẫn đi bộ: trong 40 m cuối vận tốc ra ngoài giảm tuyến tính về 0 + đẩy nhẹ vào; không ra khỏi biên. Sương dày dần ở rìa theo khoảng cách camera (tới x6 mật độ trong 130 m cuối, `stage.setEdgeFog`, chỉ uniform). Dòng "Hết khu vực" hiện khi ép sát biên, ẩn sau ~1,5 s. Núm: `CFG.bounds`. Mã: player.js `_bound`, config.js `boundsFromManifest`, ui.js `setEdge`, stage.js `setEdgeFog`. Selftest mục 9. Ảnh `_shots/d27/edge_hint.png`.

## D19 chọn nhân vật (Cập nhật: 2026-12-21)
- Màn hình bắt đầu có hàng chọn "Nhân vật": Chim Lạc (mặc định), Hạc, Cò trắng, Bồ câu; lưu ở localStorage `hoguom.char`; URL `?char=chimlac|hac|co|bocau`. Mỗi nhân vật có glb riêng (`assets/characters/*.glb`, bồ câu = `pigeon.glb`) và bảng số riêng `CFG.chars` (va chạm, camera, tốc độ, quay, đà, tụt khi lượn, tốc độ clip). Mã: `src/characters.js`, `pigeon.js`, `player.js`, `config.js`, `ui.js`, `index.html`. Kiểm: `?autostart=1&selftest=1&q=low&char=<id>`. Dựng asset: `pipeline/characters/README.md`. Ảnh: `_shots/d19/`.

## Kiểm web v28 (Cập nhật: 2026-12-21)
- Bấm nút "Hạc" bằng chuột thật ở màn bắt đầu: nhân vật đổi, lưu `hoguom.char=hac`, vào game vẫn là Hạc. Sửa: main.js bỏ kết quả nạp muộn nếu game đã bắt đầu; characters.js dùng `Object.hasOwn`, id URL sai thì dùng id đã lưu rồi mặc định (`?char=constructor` không lỗi); pigeon.js `_clear()` không dispose mô hình đã cache.
- Near-detail chất lượng Cao: tầm hiện 150/175 -> 130/155 m, đổ bóng 75 -> 60 m (street high 27 -> ~40 fps). Ảnh `_shots/v28/`.

## D18 streaming (W1a) (Cập nhật: 2026-12-21)
Bật bằng `?stream=1` (mặc định vẫn v1, không đổi). Thiết kế: `docs/D18_PLAN.md`; dữ liệu: `pipeline/README.md` "Hợp đồng D18 tile". `?region=<id>`, `?regionUrl=<url region.json>` (debug, cần CORS).
- Luồng: `loadRegion` (manifest v2 → `regions/<id>/region.json`) → `features/water.glb` (hồ + kè + Ground_Base) + `features/landmarks.glb` → `materials.glb` → `stream.prime` quanh điểm xuất phát (city + va chạm trong 300 m) → menu. Chim ở ô chưa có va chạm bị giữ tại chỗ (`app.streamHeld`) tới khi ô sẵn sàng (R/teleport cũng vậy).
- `stream.js`: ưu tiên theo khoảng cách (camera và điểm chim + vận tốc 3 s) × hướng nhìn, ô dưới chim ghim; ≤ 3 tải; attach 1 tile/khung theo generator trong 4 ms/khung; BVH từng mesh trong 3 ms/khung chỉ cho ô ≤ 250 m quanh chim; gỡ trễ 4 s ở 1,25 × tầm, dispose đủ (geometry + BVH), ngân sách byte `gpu` theo mức chất lượng cắt đuôi cố định (không giật lên xuống). `materials.js`: vật liệu tile → bản dùng chung (từ `materials.glb`), vá đúng thứ tự v1, mesh mồi làm nóng → tile mới không biên dịch shader. `world.js`: `addMesh/removeTile`. `assets.js`: `mergeTileSteps` (gộp theo tile). `CFG.stream` trong `config.js`.
- TẠM THỜI (W1b sẽ làm theo tile): `near_detail.glb` (NearDetail toàn cục), `trees.json` + cây, `props.glb`/`roofprops.json`, cỏ 3D (bề mặt chỉ từ tile nạp lúc khởi động), `water.js` gương (danh sách ẩn được giữ bằng onAttach/onDetach), tile `near.glb/props.json/trees.json` chưa đọc. Biên bay vẫn theo bbox (W2 làm theo mặt nạ tile). Chưa có chọn vùng/spawn trên menu.
- Kiểm: `?autostart=1&stream=1&selftest=1&q=low|high` (39/39 PASS cả hai, v1 31/31 PASS) gồm nhóm `stream-*` (streamtest.js). Đo 2026-12-21 (iGPU, `--fpscap`): attach 6–57 ms mỗi tile (bước dài nhất 25 ms ở Thấp, 6 ms ở Cao; đây là 1 nhóm `mergeGeometries` không chia nhỏ được), BVH tới 20 ms/mesh, bay xuyên 2 ô: khung dài nhất 67 ms, không khựng > 100 ms, số chương trình shader không đổi (82). Compile shader lúc khởi động 8,0 s (Thấp, `?glsldebug=1`). Tải 52 ô trong tầm 700 m ≈ 60 MB ước tính.

## D18 streaming (W1b)
Cập nhật: 2026-12-21. Với `?stream=1`, near detail, đồ mái, cây, cỏ và nước theo từng tile; KHÔNG tải `near_detail.glb`, `trees.json`, `roofprops.json` (v1 không đổi).
- `stream.js` tải thêm `near.glb`, `props.json`, `trees.json` của tile cùng lúc với `city.glb`; `main.js` gắn qua `stream.layerAttach` / `onDetach` (`tl.key`).
- `neardetail.js`: `addTile/removeTile`; lưới R8 cấp 1 lần theo `region.cellRange`, `uNearG` = (ix0, iz0, nx, nz); ô gỡ ghi 0; luật hiện/ẩn + bóng giữ nguyên. Vật liệu qua kho dùng chung, `useAtlasOnNear` gắn 1 lần.
- `props.js`: InstancedMesh theo tile, dispose khi gỡ. `trees.js`: `addTrees/removeTrees`, buffer mỗi biến thể tăng gấp đôi, impostor bake 1 lần. `grass.js`: bề mặt theo tile (`queueTile/removeTile`). `water.js`/`world.js`: gương cắt theo hộp nước (350 m), `world.setWater` nhận nhiều mặt nước.
- Kiểm: `?autostart=1&stream=1&selftest=1&q=low|high` thêm 6 bài `w1b-*`. Kết quả 2026-12-21 (`--fpscap`): v1 Thấp 31/31, Cao 31/31; stream Thấp 45/45; stream Cao 44/45 (`stream-no-leak`: số hình học 656 -> 748 sau khi bay đi bay về). Review 2026-12-21: không rò — số đó là ô near upload khi vẽ (≤ 155 m) và giữ tới khi tile gỡ; bài kiểm bỏ chúng ra (như chunk cỏ), thêm điều kiện số hình học đã upload mà rời scene không tăng; ngưỡng về 5 %. Tổng stream = v1: 1012 cây, 13.848 đồ mái, 234 ô near. Bay 96 m qua biên ô: khung dài nhất 33 ms, lát attach dài nhất 12,5 ms.
- Review 2026-12-21: buffer instance cũ của cây được giải phóng khi tăng gấp đôi (`geometry.dispose()`); tint/seed cây theo vị trí; near tile có `_ao` (finishTile).
- Chưa làm: đo fps 8 góc stream vs v1; stream hơn v1 2 chương trình compile 1 lần lúc đầu (không tăng khi bay): 1 depth có `uv` + map (chưa rõ mesh nào) và 1 biến thể `M_facadeAtlas` near chưa có normal map (vật liệu near tile lấy bản thư viện không texture trước khi atlas gắn map/normal).

## D18 S3 (W2) (Cập nhật: 2026-12-21)
- Mặc định là stream: có `regions/<id>/region.json` trong manifest thì `?stream=1` không cần nữa; `?stream=0` ép đường v1 (city.glb nguyên khối, biên bbox D27); không thấy region.json cũng rơi về v1 (cảnh báo console).
- Biên bay (stream): `src/bounds.js` `TileMaskBounds` = hợp rect các tile ĐÃ DỰNG trong region.json (không phải tile đang nạp). Khoảng cách tới biên = khoảng cách tới tile chưa dựng gần nhất (dò 3x3 quanh chim) trừ `CFG.bounds.inset` (60 m); dải mềm 40 m, đẩy ngược, sương rìa (`stage.setEdgeFog` qua `player.edgeDistOf`), dòng "Hết khu vực" y như D27. Hình chữ L/lõm đúng (góc lõm bo tròn theo khoảng cách Euclid). v1 giữ `RectBounds` (bbox). ha-noi: x -740..740, z -740..940.
- Chọn khu vực + xuất phát: màn bắt đầu có hàng "Khu vực" (từ `manifest.regions`) và "Xuất phát" (từ `region.spawns`); 1 mục thì ẩn hàng, chỉ còn dòng tên. Nhớ `localStorage phieudu.region` (try/catch); thứ tự chọn vùng: `?region=` > đã nhớ > `defaultRegion`. `?spawn=<id>`. Đổi khu vực = lưu + nạp lại trang với `?region=` (bỏ hết tile, feature, vật liệu, hệ thống của vùng cũ; không có đường rò). Yaw của spawn tính bằng radian.
- Ngân sách/LRU (`stream.js`): byte `gpu` (city + near) mỗi tile; `CFG.stream.budgetMB` = phone 245 / Thấp 370 / Cao 520 / Tối đa 740 (2026-12-22 nhân 1,23 sau dựng lại BH5: cả 72 tile 278 -> 341 MB, vòng Thấp 700 m ~308 MB, Cao 1000 m 341 MB; cũ 200/300/420/600). Vượt ngân sách: gỡ tile NGOÀI vòng cần (`want`: dưới chân, trong `collideR`, trong tầm và trong ngân sách) theo thứ tự lâu nhất chưa cần (`lastWant`), tile đã tới hạn gỡ trước; vòng cần không bao giờ bị gỡ. `stats.evicted`, `stats.peakGpuMB`.
- 2026-12-30: số đo trên đã cũ: cả 72 tile nay 630 MB, vòng xấu nhất 591 MB (700 m) / 630 MB (1000 m); ngân sách giữ nguyên nên tầm nạp đủ ở chỗ xấu nhất ~405 m (Thấp) / ~570 m (Cao). `stream.js` chỉ tải ô ngoài vòng va chạm khi còn vừa ngân sách (gỡ ô cũ trước).
- Làm nóng: mồi vật liệu (`MaterialStore.addPrimers`) + biên dịch trước menu như W1b. Đo 2026-12-21 q=low: 82-83 chương trình ở cả v1 và stream lúc khởi động (cùng tập cacheKey).
- Sửa 3 FAIL còn lại (2026-12-21, vòng nghiệm thu):
  1. `edge-walk-outward-stops` — gốc là DỮ LIỆU, không phải test: lưới tile 200 m thò ra ngoài dữ liệu đã dựng (đông x>623 ~117 m, nam z>808 ~130 m không có đất), nên biên theo mặt nạ tile (x 740) nằm giữa khoảng trống. Sửa mã: `TileMaskBounds` nhận thêm `clip` = `region.bbox` (cách `inset` 60 m) → ha-noi lại x -667..563, z -682..748 như D27/v1; mặt nạ tile vẫn quyết định ở chỗ tile chưa dựng. Khi pipeline sinh đất đủ tile thì chỉ việc nới `region.bbox`.
  2. `stream-no-leak` — không rò: sau chuyến đi-về còn ít tile hơn (62 -> 57) vì `keep` không còn cắt 1,15x ngân sách. Mốc đầu giờ lấy ở điểm xuất phát sau khi đi từ góc xa (cùng đường với lượt về) nên tập tile gần như bằng nhau; số hình học kỳ vọng tính theo số tile đang gắn; luật rò thật giữ chặt (texture, va chạm, hình học đã upload mà rời scene, ±5 %).
  3. `stream-no-new-programs` chập chờn — gốc: vật liệu độ sâu bóng DÙNG CHUNG của three (`_depthMaterial`) chỉ đọc `.map` của mesh đang vẽ khi chương trình được dựng LẠI (mesh loại mới: instanced, skinned, màu 4 thành phần...), nên cùng shader `depth` lúc có token `uv`, lúc không, tùy mesh nào gặp trước (BldgTile_*_M_wallbay/M_wallwin_a có `map`, không alphaTest). Cùng mã, biên dịch vài ms. Selftest so chương trình bỏ token `uv` của `depth` (`progId`), và ghi mesh/vật liệu làm tăng số chương trình (`made by` trong info).
  Thêm: `bound-mask` sửa kỳ vọng (test cũ sai số); `Ground_Base_<tx>_<tz>` trong city.glb tile chấp nhận như mesh đơn (không khớp regex gộp, vẫn vẽ + va chạm), ẩn khỏi gương hồ như GroundTile.
- Selftest mới (`?selftest=1`, mặc định stream): `stream-teleport`, `near-lookup`, `budget`, `bound-mask`, `region-picker`; `stream-spawn-ready` thêm near. `?stream=0`: 31/31 PASS (low).
- Selftest nghiệm thu 2026-12-21 (`--fpscap`): q=low stream 50/50, q=low `?stream=0` 31/31, q=high stream 50/50, q=high `?stream=0` 31/31. (q=high: vùng nhỏ hơn tầm Cao nên bài gỡ tile/near-lookup tạm dùng tầm Thấp 700 m; ghi trong streamtest.js.)
- fps đo lại khi máy rảnh (review 2026-12-21, `sh tools/mx.sh <cổng> "" | "&stream=0"`, 1 lần/ô, iGPU, 1600x900; cột thêm: lượt vẽ/khung, số tile):

| Góc | Thấp stream | Thấp v1 | Cao stream | Cao v1 |
|---|---|---|---|---|
| overview | 73,0 (542 lượt, 53 tile) | 48,7 (492) | 26,8 (672, mới 22 tile: còn đang nạp, khựng 267 ms) | 33,1 (764) |
| street | 80,1 (494) | 71,6 (361) | 30,8 (902, DPR tự hạ 0,85) | 60,9 (506) |
| thaprua | 75,9 (398) | 51,5 (319) | 35,4 (713, 71 tile) | 48,5 (552) |
| thehuc | 52,4 (477) | 51,7 (417) | 33,9 (812) | 39,7 (624) |

  Kết luận: Thấp stream >= v1 cả 4 góc. Cao stream CHẬM hơn v1 15–49 % (street −49 %): tầm Cao 1000 m nạp gần hết vùng (61–71 tile, ~270 MB) và mỗi tile gộp mesh theo 200 m (`mergeTileSteps`) thay vì 300 m như v1 (`mergeTiles`), cộng near/props/cây theo tile → lượt vẽ +30–78 %, mesh hiện +43–55 % (tam giác không tăng đều: thehuc 1576k vs 1652k). CHƯA sửa. Đề xuất: Cao/Tối đa tạm dùng v1 (hoặc tầm stream Cao 700 m) tới khi gộp mesh nhiều tile/giảm lượt vẽ.
- Ảnh: `web/_shots/w2/menu_picker.png` (menu; hàng "Khu vực" ẩn vì chỉ có 1 vùng), `edge_fog_east.png` (chưa phải ảnh sát biên: cần chụp lại với camera sát x 563).

## Hiệu năng stream ở Cao (Cập nhật: 2026-12-21)
- Nguyên nhân (đo thaprua Cao, mesh trong khung, pass chính): stream 491 vs v1 366 mesh. (1) Đồ mái (`props.js`) chia chunk theo ô 200 m của TỌA ĐỘ từng món: ~3 % món nằm quá biên tile đẻ thêm tới 4 chunk mỗi loại (903 chunk vs 662 của v1). (2) Mesh thành phố gộp theo tile 200 m: 24 mesh mỗi vật liệu trong tầm vs 14 của v1 (gộp 300 m). near/cây không đổi. (3) Bảng đo cũ SAI chỗ: `cam=street` ở stream không cùng chỗ với v1 (pickStreet chỉ thấy va chạm 250 m quanh điểm xuất phát) và đo khi stream còn đang nạp.
- Sửa: `props.js` mỗi tile MỘT chunk; `cam=street` stream xuất phát (94,-294) như v1; `tools/m3x.js` chờ stream rảnh (≤ 60 s) rồi mới đo; `batch.js` `TileBatcher` gộp tile 2x2 (400 m, `CFG.stream.batch`, `?batch=1` để so) thành một mesh mỗi vật liệu.
- KHỰNG khi tile vào/ra: bản `batch.js` đầu dựng buffer MỚI cho cả nhóm mỗi lần (chép vài MB + tải lại GPU, lát attach 25–50 ms): bài `w1b-no-hitch-crossing-tiles` rớt 100–133 ms (batch=1: 66,7 ms). Sửa: buffer có dung lượng dư (x1,35), tile vào = chép vào chỗ trống + `addUpdateRange` chỉ dải đó, tile ra = dồn các phần sau xuống + tải lại đuôi; dựng mới chỉ khi hết chỗ. Sau sửa, trong cửa sổ bay thao tác batcher = 0 ms; 5 lần chạy selftest Cao sau sửa: khung dài nhất 116,7 (lần đầu, máy nhiễu) / 66,7 / 66,8 / 83,5 / 66,8 ms. Chi tiết `src/_docs/batch.js.md`.
- Selftest nghiệm thu 2026-12-21 (`--fpscap`): stream Thấp 50/50, stream Cao 50/50, `?stream=0` Thấp 31/31, Cao 31/31.
- fps đo sạch 2026-12-21 (`sh tools/mx.sh <cổng> "" | "&stream=0"`, không `--fpscap`, đợi stream rảnh, 1600x900, DPR tự thích ứng như khi chơi; lượt vẽ/khung trong ngoặc):

| Góc | Thấp stream | Thấp v1 | Cao stream | Cao v1 |
|---|---|---|---|---|
| overview | 93,5 (383) | 53,6 (492) | 29,2 (669, DPR 0,85) | 36,4 (764) |
| street | 67,0 (338) | 55,9 (361) | 58,5 (488) | 52,5 (506) |
| thaprua | 78,1 (287) | 68,8 (319) | 46,4 (529, DPR 0,85) | 44,2 (552) |
| thehuc | 87,1 (372) | 60,7 (417) | 38,6 (581, DPR 0,85) | 35,2 (624) |

  Trước (bảng D18 S3 W2): Cao stream street 30,8 / thaprua 35,4 / thehuc 33,9 / overview 26,8. Giờ stream >= v1 ở 7/8 ô (thấp hơn chỉ overview Cao: −20 %).
- CÒN MỞ: overview Cao (camera bay cao nhìn cả khu) chậm hơn v1 vì ràng buộc là TAM GIÁC, không phải lượt vẽ: nhóm 400 m bị vẽ nguyên khi chỉ một góc lọt khung nhìn → 1863k tam giác vs 1567k của v1 (batch=1: 1472k). `adapt=0`, cùng ô: batch=2 22,7 fps, batch=1 29,1, v1 29,8 (máy nhiễu về sau, các ô khác đo lại lần hai không dùng được). Hướng tiếp: (a) vẽ theo từng phần của nhóm (cắt khung nhìn từng tile bằng `geometry.groups` hoặc `BatchedMesh` — BatchedMesh thêm biến thể shader USE_BATCHING cho mọi vật liệu tile, cần kiểm thời gian compile và `stream-no-new-programs`), (b) pass bóng/gương bỏ mesh nhóm ở xa, (c) InstancedMesh chung cho đồ mái giữa các tile.
- Ảnh `_shots/w2/edge_fog_east.png` (x 545, z 100, nhìn đông, cách biên ~25 m): sương rìa đã dày, mặt đất phía đông tan vào màn sương xám, không thấy mép cắt cứng hay khoảng trống đen.
- Công cụ: `tools/prof2.js` (thời gian + lượt vẽ + tam giác từng pass), `tools/prof3.js` (lượt vẽ theo lớp trong khung nhìn), `tools/cpu2.js`.

## Vỉa hè thật và bớt chói nắng (Cập nhật: 2026-12-22, anh yêu cầu mục 3 + 7)
- Vỉa hè / đường dạo hồ (`M_pavement`) nay vẽ bằng shader theo toạ độ thế giới (`patchPavementMaterial` trong `src/groundmat.js`), bỏ ảnh lục giác. Gạch 20-50 cm: bê tông xám 40 / 30 / tấm 50 ở phố, đá 30 và gạch đỏ 22x11 xếp so le gần hồ (theo trường khoảng cách tới hồ `uWet` + nhiễu vùng). Mỗi viên có màu, độ nghiêng riêng (bump), viên thay xi măng, viên nứt, viên mất (lộ đất), mạch bẩn / rêu, mảng đổ xi măng có khe cắt 1,4 m, mảng nhựa vá, vệt dầu, vệt mòn, bẩn chân tường (đọc `_ao` đã nướng; chỉ khi vật liệu đã bọc AO). Xa hơn 0,05-0,16 m/điểm ảnh thì mờ dần về màu trung bình (vừa rẻ vừa hết rung). Không thêm texture: chỉ đọc `uGT` (ảnh đất làm hạt) và `uWet`. Không thêm program mới (vật liệu dùng chung, vá trong `materials.js` / `main.js` như cỏ). Rêu "gần cỏ" chưa có dữ liệu khoảng cách tới cỏ: dùng gần hồ + chân tường làm thay thế.
- Chói nắng: bloom Cao/Tối đa giữ ngưỡng 1,8 nên cả vùng trời quanh mặt trời và tường sáng đều toả sáng, phủ trắng nửa khung. Nay `CFG.bloom` = {strength 0,10, radius 0,45, threshold 6} (chỉ quầng mặt trời toả), HDRI nền bị cắt ở `CFG.skySunClip` = 16 (đĩa mặt trời còn sáng nhất nhưng không đổ năng lượng khổng lồ vào bloom / tia sáng), tia sáng Tối đa `godrays.intensity` 0,55 -> 0,42. Thấp không có bloom nên không đổi. Ảnh trước / sau: `web/_shots/fix37/before_*.png`, `after_*.png`.

## Bỏ hoàn hảo: web (Cập nhật: 2026-12-22, dở)
- Góc mềm ở xa: `?soft=0|1` (uniform `uSoft`), chi tiết web/src/_docs/buildingmat.js.md mục "Góc mềm ở xa". Chưa chụp A/B.
- Kiểm lại sau dựng lại: selftest stream Thấp 50/50 (lần 1; lần 2 49/50: `stream-attach-steps` bước attach 100 ms, BVH 59 ms), stream Cao 49/50 (`w1b-no-hitch-crossing-tiles` max 233 ms, 13 khung > 50 ms khi vào tile), `?stream=0` Thấp 31/31, Cao 31/31. Khựng là THẬT (tile 55,6 -> 66,3 MB). `w1b-totals-vs-v1` sửa lấy tổng v1 từ file (props 13861). Ngân sách nhân 1,23 (xem mục D18 S3).
- X3595 "gradient instruction used in a loop": cùng log với `f_ApplyFXAA` = pass FXAA của three (vendor), có từ 2026-12-21, không phải shader vỉa hè; chỉ Thấp.

## Sửa khựng khi vào ô mới (Cập nhật: 2026-12-23)
- Gốc (đo `tools/attachprof.js`, A/B chạy liền nhau `?attach=v0` = đường cũ): (1) `assets.mergeTileSteps` gọi `clone().applyMatrix4()` + `mergeGeometries` cho cả nhóm vật liệu trong MỘT bước: 35–92 ms mỗi bước, tổng ~1,25 s CPU cho 30 tile; (2) BVH SAH của mesh va chạm 3–7k tam giác: 30–34 ms một khung. Giải mã Draco đã chạy trong worker (DRACOLoader), near/props/cây/cỏ mỗi tile < 2,5 ms, upload GPU trong khung bay ≈ 0 MB: không phải gốc.
- Sửa: `batch.js attachSteps` chép thẳng từng mesh ô vào buffer nhóm 2x2 (≤ 32k đỉnh mỗi bước, hộp bao tính khi chép, buffer lớn lên theo khúc); `world.addMesh` dùng BVH `CENTER` cho tile; stream hoãn gỡ tile khi đang attach; nhãn từng bước + `stream.prof`.
- A/B liền nhau (máy sạch sau khi tắt Edge chạy ngầm), cùng chuyến bay 9 s: bước attach dài nhất Thấp 91,8 → 5,0 ms, Cao 49,6 → 9,0 ms; BVH dài nhất 32,1 → 6,1 / 34,3 → 12,0 ms; tổng CPU attach (Thấp) 1245 → 148 ms, BVH 426 → 91 ms. Khung dài nhất khi bay: Thấp 153 → 98 ms; Cao 102 → 101 ms (ở Cao khung dài là do render GPU 95–140 ms, không có việc stream trong khung đó).
- Selftest `--fpscap` 2026-12-23: stream Thấp 50/50 (bước 9,3 ms, BVH 24,5 ms, khung bay dài nhất 66,7 ms), stream Cao 50/50 (10,7 / 14,7 / 83,3 ms), `?stream=0` Thấp 31/31, Cao 31/31.
- "Tải lần đầu 90–240 s dưới selftest" là hiểu nhầm: `shot.mjs --selftest` in `ready after` khi CẢ selftest xong. Thời gian tải thật nay ở `__selftest.loadMs`: stream Thấp 37,9 s, Cao 71,6 s; v1 49,9 / 47,4 s (máy còn nhiễu: một Edge headless của dự án khác đã chiếm ~4 nhân từ 2026-12-22 19:30 tới khi bị tắt giữa phiên).
- CHƯA làm: lượt đo fps 8 góc (mx.sh) sau sửa; city 25,8 MB / 72 tile (~9,7 byte/đỉnh, 8 thuộc tính) — đề xuất phía pipeline trong HANDOFF.

## Đường phố thật (D31, 2026-12-23)
- `groundmat.js` thêm `patchAsphaltMaterial` (vạch sơn, rãnh, ghi, ướt, vệt bánh xe, vá, nứt, nắp cống) cho tile mới; `materials.js` gọi nó thay `patchRoads` khi có bộ ground. Tile cũ giữ kiểu v2. Bó vỉa đá: mặt ngang cao 0,16 m trong shader lát vỉa hè.

## Màn hình bắt đầu: chọn nơi đến (D29, 2026-12-23)
Anh quyết định 2026-12-23: vào game là chọn nơi trước. Mã: `src/startscreen.js` + `src/startscreen.css`, móc vào `main.js` ngay trước `init()`; server: `setup/regionapi.py` (dùng chung cho `serve.mjs` và `setup/play.py`).

**Luồng.** Màn "Bạn muốn đến đâu?" → thẻ nơi đã dựng, xếp theo thành phố (vùng cùng thành phố chung hệ tọa độ, sau này bay qua lại được; chưa làm phần bay) → bấm thẻ: `params.set('region', id)` rồi `init()` nạp như D18 W2 (giống `?region=`, lưu `phieudu.region`). Có server: ô tìm "Gõ tên một nơi, ví dụ Hồ Gươm" → "Tìm" → nơi đã có thì nút "Vào"; nơi mới thì hỏi "Bạn muốn đến nơi nào?" (khi nhiều ứng viên), "Bạn muốn dựng rộng chừng nào?" (Nhỏ 1 km · Vừa 2 km · Lớn 3 km), ước tính (ô · phút · MB · nguồn dữ liệu có · "Công trình nổi tiếng sẽ chưa có.") → "Dựng" → màn tiến độ (các bước, bước đang chạy, thanh, dòng trạng thái, đã chạy + còn khoảng, "Hủy"; xong "Vào chơi"; lỗi "Thử lại"/"Quay lại"). Tải lại trang: hỏi `GET /api/build` rồi bám lại việc đang chạy (hoặc việc vừa xong chưa xem, `phieudu.jobSeen`). Trong menu có "Đi nơi khác" quay về màn này.

**Không có server** (host tĩnh, PWA Android): `GET api/regions` hỏng → đọc `assets/manifest.json`, ẩn ô tìm; chỉ hiện nơi đã dựng. Manifest không có vùng → đi đường v1 như cũ.

**Bỏ qua màn này:** `?autostart`, `?selftest`, `?region=` (đổi vùng trong menu), `?regionUrl=`, `?stream=0`.

**API** (chỉ 127.0.0.1; Host/Origin khác máy này → 403; POST phải `application/json`; thân ≤ 8 KB; lỗi trả `{error_vi}` một câu):
| Điểm cuối | Vào | Ra |
|---|---|---|
| `GET /api/regions` | — | `{regions:[{id,name,tiles,bytes,thumb,city,frame}], defaultRegion, canBuild:true}` (đọc lại manifest mỗi lần: vùng mới hiện ngay, không cần khởi động lại server) |
| `POST /api/resolve` | `{q}` | đầu ra của `makeregion --resolve-json` (`existing_region_id` không có trong manifest → null) |
| `POST /api/estimate` | `{lat,lon,name,sizeKm?}` | đầu ra của `makeregion --estimate-json` `{tiles,estMinutes,estMB,sources}` |
| `POST /api/build` | `{lat,lon,name,sizeKm?,id?}` | `{jobId}`; 409 khi đang dựng việc khác; 503 khi chưa có `pipeline/makeregion` |
| `GET /api/build` | — | `{job:null}` hoặc `{job:{jobId,name,request,fake,startedAt,running,progress}}` (`progress` = file `--progress-json`; pid chết giữa chừng → `error`/`cancelled`) |
| `POST /api/build/cancel` | `{}` | `{ok}` (tạo `<progress>.cancel`) |
Thêm `fake:true` vào thân (UI `?fakebuild=1`) = dữ liệu mẫu + việc giả 6 bước × `FAKE_STEP_S` (6 s).

**CLI** (agent khác viết, gọi bằng mảng đối số dạng `--opt=giá trị`, không shell): `python -m pipeline.makeregion --resolve-json=<tên>` · `--estimate-json --pick-lat= --pick-lon= --name= [--size-km=]` · `--yes --pick-lat= --pick-lon= --name= [--id=] [--size-km=] --progress-json=<path>` (việc dài, ghi nguyên tử `{state,step,stepIndex,steps[{id,title_vi,state,sec}],pct,msg_vi,etaS,startedAt,regionId,error_vi,logTail}`; hủy = file `<path>.cancel`). Việc dựng chạy nền ưu tiên BELOW_NORMAL, giới hạn 5 luồng (env), file ở `data/work/jobs/` (`current.json`, `<jobId>.json`, `<jobId>.log`), một việc một lúc.

Ảnh: `web/_shots/start/` (1 màn đầu, 2 tìm "ho guom", 3 nơi mới + câu hỏi, 4 tiến độ, 5 tải lại vẫn bám, 6 đã hủy).


## Giao diện dựng vùng (2026-12-24)

Dựng vùng mới ngay trong game, thấy tiến độ, không cần gõ lệnh. Chạy với server máy nhà (`node web/serve.mjs` hoặc `python setup/play.py`).
- Màn "Bạn muốn đến đâu?": gõ tên (sai chính tả, không dấu vẫn được) → chọn nơi → chọn cỡ Nhỏ 0,4 / Vừa 0,8 / Lớn 1,2 km → ước tính (số ô, phút, MB, nguồn có, "Nối liền với <vùng>") → Dựng. Nơi dựng dở → "Dựng tiếp".
- Màn tiến độ (`builder.js drawProgress`): các bước + thời gian, thanh % + đã chạy + còn khoảng, bản đồ ô (chờ / đang tải / đang dựng / đang kiểm tra / xong / lỗi / dùng chung với vùng khác), dòng trạng thái ("Đang chờ máy rảnh" khi máy đang dựng việc khác), hộp "Chi tiết" (log cuối), Dừng. Xong → tóm tắt (thời gian, dung lượng, nguồn + ghi công, còn thiếu) + "Vào chơi". Lỗi → một câu + "Thử lại". Tải lại trang vẫn bám lại việc.
- Trang "Các vùng đã dựng" (`?manage=1`; nút dưới ô tìm, ở menu bắt đầu và menu tạm dừng): tên, số ô, MB, ngày dựng, "Dựng dở"/"Có phần cũ"; Vào, Dựng lại phần cũ / Dựng tiếp, Xóa (hỏi lại tại chỗ; vùng chính hỏi 2 lần; xóa = dời vào `data/work/_trash/`).
- Thử không cần CLI: `?fakebuild=1` (việc giả cùng dạng JSON), `&fakefail=1` (giả lỗi Overpass). Ảnh: `sh web/_shots/builder/run.sh` → `web/_shots/builder/*.png`.
- File: `src/startscreen.js` (luồng), `src/builder.js` (màn), `src/startscreen.css`, `index.html` (`#wManage`, `[data-regions]`), API `../setup/regionapi.py`, CLI `../pipeline/makeregion/README.md` mục "Giao diện dựng vùng".

## Nhìn gần không giả: bóng tiếp xúc và khử răng cưa (2026-12-23)
Cho Cao và Tối đa (Thấp không đổi, không tạo pass nào). Mã: `src/nearfx.js` (lắp vào chuỗi hậu kỳ, số mặc định mỗi mức `NEAR_DEFAULTS`, `CFG.quality.<q>.contactShadows|taa` đè lên), `src/contactshadow.js`, `src/taa.js`, `src/maxfx.js` (`CSM_NEAR`). Móc: 2 dòng trong `stage.js` (`installNearFx(this)` cuối `_buildComposer`).
- Chuỗi mới: cảnh -> GTAO -> **bóng tiếp xúc** -> tia sáng -> DOF -> **TAA** -> bloom -> phơi sáng -> OutputPass. TAA bật thì tắt FXAA/SMAA.
- Bóng tiếp xúc: tia ngắn trong depth về phía nắng (Cao 12 bước / 0,5 m / tắt dần tới 35 m / target 0,75; Tối đa 16 bước / 0,6 m / 60 m / đủ cỡ), sắc ở chỗ chạm, nhạt ra xa. Đồ vật nhỏ (điều hòa, biển, bó vỉa, chân chim) hết "lơ lửng".
- TAA: lệch camera dưới 1 điểm ảnh (Halton 8), chiếu ngược bằng depth + camera khung trước, kẹp lịch sử theo 3x3 láng giềng (YCoCg, phương sai) chống bóng ma, trộn nhiều khung mới hơn khi bay nhanh, làm nét nhẹ khi ra. Bớt lấp lánh dây điện, lan can, song cửa, ánh lóe; làm mịn nhiễu PCF.
- Bóng nắng Tối đa: 4 tầng 28 / 105 / 392 / 1400 m (cũ 3 tầng, tầng đầu ~235 m), độ mềm PCF theo tầng (gần sắc, xa mềm), bias tính theo mét mỗi tầng. Sửa lỗi cũ: tầm sâu bóng chung 2000 m làm bias -0,0002 thành lệch 0,4 m (bóng hở khỏi bó vỉa, đồ vật).
- Cờ URL: `cs=0|1` (bóng tiếp xúc), `taa=0|1` (0 = SMAA/FXAA cũ của mức), `taasharp=0..1`, `csmx=0` (tầng bóng cũ), `nearfx=0` (không lắp gì).
- Thử: `_shots/postfx/` (`harness.js` eval đo từng phần trong 1 lần tải trang với `&hx=measure`; `batch.sh` ảnh trước/sau 4 góc x Cao/Tối đa + đo; `compare.py` ghép ảnh kèm cắt 100 %).
- Giới hạn: vật chuyển động không có vận tốc riêng (chim, người, cây lay dựa vào kẹp láng giềng, viền có thể mờ nhẹ khi bay nhanh); bóng tiếp xúc là pass sau chiếu sáng nên ở chỗ đã có bóng có thể tối thêm chút như AO; không có PCSS thật (bộ lấy mẫu bóng của three so sánh bằng phần cứng). SSR chưa làm.
- fps (iGPU, chỉ tham khảo, không phải mục tiêu): CHƯA ĐO — game treo màn tải lúc làm (lỗi chung đang được main sửa); đo bằng `sh _shots/postfx/batch.sh` khi hết treo.

## Nhìn gần không giả: vật liệu tường và mặt đất (2026-12-23)
- Mã: `src/walldetail.js` (mới, doc `src/_docs/walldetail.js.md`), móc ghi "walldetail" trong `src/buildingmat.js` (phần tường), `src/groundmat.js` (vỉa hè + nhựa đường). Ảnh: `assets/walldetail/` (ambientCG CC0: Plaster003, PaintedPlaster017, Bricks097, Concrete034, Tiles036, Asphalt031; 3,74 MB gồm bản 512 + 1024), dựng bằng `python web/tools/walldetail_pack.py`.
- Dưới ~26 m (đủ ở 12 m): ảnh màu + pháp tuyến + độ nhám thật cho tường (vữa, sơn bong, gạch lộ chỗ bong, bê tông, gạch men ốp) và vỉa hè/nhựa đường; lát lục giác + ảnh đã lọc tần số thấp nên không lộ lặp; rêu mốc chân tường theo hạt ảnh.
- Mọi mức (rẻ, chỉ toán): tầng cao bạc nắng, màu trôi dọc mặt tiền; nhà kính hiện đại: mỗi tấm kính nghiêng lệch nhẹ (phản chiếu gãy từng tấm), đố nổi, tấm nhôm có mạch ghép và phản chiếu nhẹ.
- Mức: Thấp không tải ảnh (chỉ phần rẻ); Cao tải bản 512, Tối đa bản 1024, tải lười khi đổi mức. `?wd=0` bỏ hẳn (so A/B, cả thời gian biên dịch); `?wdk=` độ mạnh; `?wdn=&wdf=` khoảng cách đủ/hết.
- Ban công đúc thật (massing vòng 2): lô có bit `_BA.y += 32` không vẽ sàn/lan can phẳng nữa (xem `src/_docs/buildingmat.js.md`).

## Nhìn gần không giả: phòng sau kính (2026-12-23)
- Cửa sổ ở Cao/Tối đa có phòng giả sau kính (interior mapping, toán thuần, không texture): tường, sàn (gỗ/gạch/granito), trần, 2 khối đồ, khung tranh không chữ hoặc cửa trong, rèm kéo hở hoặc rèm lá hạ ngẫu nhiên, ~16 % phòng bật đèn, ban ngày tối hơn mặt tiền. Phối cảnh đúng theo góc nhìn.
- Áp cho cửa ảnh vẽ ở xa (`buildingmat.js`, mờ dần về ảnh ở ~55–180 m) và kính khối cửa 3D gần (`facadeatlas.js`, mảnh `interior_*` của `M_facadeAtlas`), cùng một hàm `intRoom` trong `src/interior.js` nên hai bên giống nhau.
- Thấp: không chèn mã (quyết định lúc tải trang theo chất lượng). `?int=0/1` ép tắt/bật, `?intdim=0.32` độ sáng phòng ban ngày.
- Đã kiểm: biên dịch riêng 2 đoạn GLSL bằng WebGL phần mềm OK (`_shots/interior/glsltest.html?int=1`). CHƯA: ảnh trước/sau + đo compile `?glsldebug=1` (`sh _shots/interior/run.sh <cổng>`: trước = `&int=0`), chỉnh `uIntDim`/độ phản chiếu theo ảnh, selftest.

## Nhà hiện đại, mặt kính thật (2026-12-24)
- Vì sao: nhà kính trắng xám ở phố cổ là chỗ giả nhất mọi ảnh (mặt phẳng, dải kính xanh nhạt, vài vạch mảnh, không chiều sâu).
- Shader `web/src/glass.js` (8 móc `[glass]` trong buildingmat.js, chỉ toán, KHÔNG thêm chỗ lấy mẫu texture — vẫn 2 chỗ atlas): 3 hệ mặt (tường kính liền / dải cửa / cửa lỗ), 5 màu kính (xanh lục lam, đồng, xám, xanh dương, xanh nhạt), 4 màu khung, kính sơn mặt sau ở dải dưới cửa, rèm cuốn cao thấp, bóng trong dưới thanh ngang + cạnh đố, bụi bậu, vệt bẩn dưới chân đố; tầng trệt kính cửa hàng có đố, chân, thanh ngang. Kính tối (phòng tắt đèn ban ngày) + phản chiếu Fresnel của môi trường (đường GLASS_REFL sẵn có, nay bật cho kính hiện đại), mặt kính nghiêng nhẹ từng ô, tia phản chiếu nằm ngang thấy dải nhà bên kia đường. Cao/Tối đa: phòng sau kính qua khe xa của interior.js (không gọi thêm `intRoom`). Ở xa: màu tối theo tỉ lệ kính + vẫn phản chiếu.
- Hình thật đi kèm: `pipeline/modernfacade.py` (cùng công thức hệ mặt/màu khung/nhịp 1,6 m), móc CHƯA áp — pipeline/README.md cùng tên mục.
- So A/B: `?glass=0` (mã cũ). Ảnh + biên dịch: `sh web/_shots/glass/run.sh <tên> [cổng] [query]` → `web/_shots/glass/<tên>_<góc>_<q>.png`, `<tên>_compile.txt`; ghép `python web/_shots/glass/compare.py`.

## Nhấp nháy cây và tường (2026-12-24)
Đo: `tools/flick2.js` (eval cho `tools/flickrun.mjs`, bản sao shot.mjs có `--cdpt` cho eval dài và `--pngdir` lưu ảnh). Camera ép đứng yên, giấu chim, tắt gió/hạt/hồ/cỏ; 1 cụm cây nhìn từ 20/60/120/250 m, 2 bức tường nhìn thẳng từ 3/8/20 m; mỗi điểm đo với từng công tắc lúc chạy (`notaa`, `noao`, `nocs`, `frzsh` = đóng băng shadow map, `noclouds`, `notrees`); `m<công tắc>` = camera trôi ngang ~0,25 px/khung, đếm điểm "lật" (sáng lên rồi tối xuống trong 3 khung). Chạy trong thư mục nháp `data/work/flicker/web` (`sh data/work/flicker/run.sh <tag> "<tham số thêm>" "<q>" "<công tắc>"`, kết quả `data/work/flicker/out/`).
- Nguyên nhân chính (Cao/Tối đa): `taa.js` chiếu lại lịch sử bằng ma trận ĐÃ RUNG (`cam.projectionMatrix` trong lúc vẽ) trong khi khung trước lưu bằng ma trận không rung → mỗi khung lấy lịch sử lệch đúng bằng độ rung Halton → cả ảnh lắc dưới 1 điểm ảnh, mọi mép (khung cửa, dây điện, cục nóng, lan can, mép lá) đổi mỗi khung. Gần thì mép to nên thấy rõ, xa mép nhỏ nên không rõ = đúng mô tả của anh. Chứng minh: `notaa` hết nháy. Sửa (đề xuất, file của agent shader): dùng `this.P` (không rung) khi dựng `invVP` (`?taafix=0` ở bản nháp = cũ).
- Cây ở xa: atlas impostor không có mipmap → thu nhỏ 2–4 lần ở 120–250 m, ngưỡng alpha lốm đốm theo vị trí mẫu (rung TAA, khi bay) → nháy, tán thưa nên trông như cây "hiện ra" khi lại gần. Sửa: mipmap + bù alpha theo mức mip (`treeimp.js`, `treemat.js`, `?impmip=0` = cũ). Chưa đo riêng phần này lúc bay (lượt đo chuyển động chưa chạy).
- Thấp, camera đứng yên: 0 % ở mọi điểm (nháy ở Thấp chỉ có khi bay → cần lượt đo `mbase`).

% điểm ảnh đổi mỗi khung, camera đứng yên (trước → sau sửa TAA + mip):

| Điểm | Thấp | Cao trước | Cao sau | Cao không TAA | Tối đa trước |
|---|---|---|---|---|---|
| Cây 20 m | 0 | 1,50 | 0,13 | 0,45 | 2,32 |
| Cây 60 m | 0 | 0,91 | 0,11 | 0,02 | 0,60 |
| Cây 120 m | 0 | 0,63 | 0,05 | 0,00 | 0,22 |
| Cây 250 m | 0,01 | 0,42 | 0,04 | 0,00 | 0,16 |
| Tường A 3 m | 0 | 1,62 | 0,06 | 0,01 | 1,47 |
| Tường A 8 m | 0 | 2,03 | 0,19 | 0,03 | 1,90 |
| Tường A 20 m | 0 | 2,01 | 0,18 | 0,13 | 1,93 |
| Tường B 3 m | 0 | 2,00 | 0,22 | 1,81 | 1,62 |
| Tường B 8 m | 0 | 2,63 | 0,19 | 0,62 | 2,47 |
| Tường B 20 m | 0 | 2,28 | 0,22 | 0,25 | 2,21 |

Còn lại: tường B 3 m và cây 20 m vẫn đổi ~0,3–1,8 % khi TẮT TAA ở Cao/Tối đa (Thấp 0) → nguồn thứ hai chỉ ở gần, không phải AO/bóng tiếp xúc/shadow map/mây (các công tắc đó không đổi số); nghi vật có gió (cây trong chậu, dây điện ở props) hoặc người đi bộ (ô nóng tập trung). Tối đa sau sửa chưa đo.

## Xe máy dựng (2026-12-24)
- Mô hình: `bikes.py` (6 loại, chi tiết 1,4–2,1k tam giác, xa 112–124), glb chung `bikes.glb` (`bikes_glb.py` thuần Python 0,62 MB hoặc `build_bikes.py` Blender + ảnh). Đặt chỗ: `bikes_place.py` → `tiles/<t>/bikes.json` {bikes:[{t,x,y,z,ry,c,p?}]} (~15 KB/tile phố cổ). Web: `web/src/bikes.js`.
- Thử 5 tile (data/work/ground): -1_-3: 259, 0_-3: 280, 0_0: 39, -1_-1: 11, 0_-1: 0 xe; ~35–40 xe/100 m phố đông (2 bên). Ảnh đặt chỗ: data/preview/bikes_place_-1_-3.png, _0_-3.png.
- CHƯA áp: hook tile_export/tiles.py/wires.py (bỏ xe hộp cũ)/assets.js/stream.js/main.js — đã gửi main. Chuỗi thử: `sh data/work/bikes/chain.sh` (ảnh web/_shots/bikes/, ảnh Blender data/preview/bikes_*.png).

## Cây thật (2026-12-24)
- Đo bóng cây: `?treeshadowdbg=1` -> `window.__treeShadowDbg` (số lượt vẽ cây trong pass bóng); `?treeshadowdbg=off` tắt bóng cây để so. Script `sh data/work/treeshadow2/dbg.sh` (chờ khóa GPU; `QS`, `V`, `TAG` đổi chất lượng / góc / tên ảnh) -> web/_shots/treeshadow2/.
- Kết quả Cao: cây có trong bản đồ bóng, tán tự đổ bóng rõ (cmp_high.jpg). Lá ảnh thật đang làm ở pipeline (treegen_tex.py), chưa vào web.
- 2026-12-24 vòng 2: hồ gương nhận bóng (`water.js _patchShadow`, `?lakeshadow=0` = cũ); lá có normal map ở Cao/Tối đa (`atlasN` .webp, Thấp không tải); bù alpha lá theo mip. Ảnh nhìn xuống vẫn chưa thấy bóng cây trên đường/hồ (cmp_toplake.jpg) — cần xem hướng nắng.

## Nhà quanh hồ đúng thật (2026-12-24)
- 2026-12-25 <!-- facades-fix-1225 -->: gốc 'nhà Pháp có dữ liệu trông trơn' = khi `MODE 0` mã 6/7 rơi vào nhánh tường hồi (`st > 4.5`). Sửa trong bản staging `data/work/facades_fix/web/src/frenchfacade.js` (tắt bộ vẫn đổi 6/7 về 2/0), CHƯA chép vào web/src (chờ ảnh + tải sạch: `sh data/work/facades_fix/shoot.sh`, ảnh `web/_shots/facades/fix/`). MODE vẫn 0.
- Anh góp ý: nhà quanh hồ toàn cửa sổ đều như tập thể. Shader thêm 2 bộ mặt tiền (`src/frenchfacade.js`, 10 móc `[facades]` trong `buildingmat.js`): **Pháp** (vữa kem/vàng, trụ, gờ tầng, khung cửa nổi, đầu vòm + đá khóa, lan can con tiện, tầng trệt dãy vòm hoặc cửa kính cao) và **nhà ống hiện đại** (ốp gạch men / tấm nhôm, cửa nhôm kính lớn, ban công kính, biển to tầng 1 chữ không đọc được).
- Mã `_BA.y` kiểu 6/7 = lô có dữ liệu thật (pipeline/facadestyle.py, chờ dựng lại). Trước khi dựng lại: mặc định `?fkit=2` áp bộ Pháp cho mọi lô Pháp + 40 % lô ống (`?fkittube=`); `?fkit=1` chỉ lô dữ liệu; `?fkit=0` như cũ.
- Ảnh thật | trước | sau: `web/_shots/facades/<view>_high.jpg` (dth, hangbai, chancam, hangda, thaprua), thời gian biên dịch `web/_shots/facades/compile.txt`; chạy lại `sh web/_shots/facades/run.sh` (chờ khóa GPU).

### Nắng sáng (2026-12-24)
- 2026-12-24 NẮNG SÁNG: trời DaySkyHDRI067B (ambientCG CC0, 2K 3,7 MB / 4K 13,7 MB; mặt trời đo 39,34°, lệch tâm 0,01°), nắng sunAzimuthDeg 110 / sunElevationDeg 39.3 (9 giờ sáng ngày xuân phân ở Hà Nội), sunColor 0xffe2bc. Cân sáng để bóng cây/nhà tối rõ (~2,5 lần): envIntensity 2.0→1.1, hemi 0.25→0.12, gi.js gik 1.6→1.0, fogColor 0xa3b1bd. Đo trời: `node data/work/rebuild_1224/exr_sun.mjs <exr>`; khảo sát 144 trời: data/work/rebuild_1224/hdri_survey.py + hdri_fetch.py. Bản cũ config: data/work/rebuild_1224/config.before_sun.js. Ảnh kiểm bóng: web/_shots/sun_1224/cmp.jpg.

- Vòng 2 (2026-12-24) <!-- facades-r2 -->: frenchfacade.js viền cửa trước lá chớp, 1 chỗ gọi → biên dịch nhẹ hơn; mặc định vẫn ?fkit=0 tới khi dựng lại có hook. Ảnh: web/_shots/facades/run2.sh + compose2.py.

### Phố sáng, trời cạnh nắng, phơi sáng (2026-12-25)
- Đo phố (`python web/_shots/light_1225/regstats.py <raw> high <tags>`, ô đường/vỉa hè so ảnh thật), ảnh light_1224 after: hangbai đường 52 (ảnh 59) b/r 1,90 (ảnh 1,21), vỉa hè 32 (ảnh 89) b/r 1,94; hangda đường 83 (ảnh 142) b/r 1,66; chancam 77 (ảnh 148) b/r 1,71; dth (đường có nắng) 140 (ảnh 71) b/r 0,91. → Đường CÓ NẮNG thì đủ sáng; đường trong BÓNG nhà (nắng 9 giờ, hướng 110°, nhà phía đông đổ bóng qua phố hangbai/hangda) quá tối và quá xanh: bóng chỉ nhận trời xanh (env) bị che, thiếu ánh nắng dội từ tường đối diện. Ev không phải nguyên nhân ở hangbai (1,11 > gốc 0,97).
- Trời cạnh nắng: `skysun.mjs` — trời 4–30° quanh nắng L 1,2–3 (x1.8) nằm sâu trong vai ACES → trắng; lớp mù (đến 25°) màu gần trung tính cũng làm thaprua xám trắng. Thêm `CFG.skyKnee` (stage.js patchSky, `?knee=0`).
- Phơi sáng: ev photomatch light_1224 = dth 1,12 · thaprua 0,62 · lakeN 0,75 · hangbai 1,11 · opera 0,65 · chancam 1,43 · hangda 1,42 → chạm cả hai đầu kẹp. Đo sáng nay bỏ trời (`autoExposure.skyWeight` 0.15, look.js `_rowWeights`).
- CHƯA XONG (dừng ở giới hạn ~60 lượt gọi): skyKnee + skyWeight mới chỉ `node --check`, chưa có ảnh; chưa sửa bóng phố; chưa chỉnh key/kẹp/tốc độ thích nghi; chưa chụp chuỗi bay; chưa selftest. Lượt chẩn đoán `sh web/_shots/light_1225/run.sh diag_variants.json hangbai,hangda,dth,chancam,thaprua,lakeN,opera high` (log `web/_shots/light_1225/diag.log`) — lượt đầu hỏng vì treemat.js của bên cây lỗi lúc đó (khung đen), chạy lại. Các bước tiếp: `web/_shots/light_1225/README.md`.

## Cây nhìn gần (2026-12-25)
- Gốc 'lá như giấy': mỗi thẻ lá = 1 chùm ảnh phẳng trên 1 mặt, màu xanh kẹo đồng đều, không xuyên sáng ở Cao; riêng phượng còn lỗi asset: lá chét trong ảnh dài 16 cm (thật ~1 cm) -> 'ngôi sao' khối.
- Sửa web (treemat.js, chỉ phép tính): thẻ gập theo đường chéo trong vertex shader, màu/độ sáng/độ nhám theo chùm, pháp tuyến pha mặt thẻ, xuyên sáng theo mặt trời sau bóng, mép lá sáng. `?tleaf=0` = cũ. trees.js: `?treelib=`, `atlasHi` ở Cao/Tối đa, `?tatlas=lo`.
- fps Cao (iGPU, --fpscap, 8 s): street 29,7 -> 30,4; dưới tán lộc vừng 33 -> 24 (đo 1 lần, cần đo lại).
- Asset staging: `data/work/trees_close/` (atlas 4096 `leaf_atlas_hi.webp`), bản phục vụ `web/_shots/trees_close/stage/`. Ảnh + script: `web/_shots/trees_close/`.

## Hồ, vỉa hè, bóng cây, độ sáng phố (2026-12-28)
Agent WEB NHANH vòng 2. Số đo + script: data/work/quick_1228/README.md.
- Vỉa hè (groundmat.js): tông mỗi viên 0.98 ± 0.12 (cũ 0.58..1.38), viên đất đen 0.4 % (cũ 1.5 %). `?pvj=0.4` = cũ.
- Bóng cây (trees.js, stage.js, config.js): lá bị khoét lỗ trong pass bóng (`?dap=0.36`, 0 = tắt); `shadowIntensity` 0.85 (`?shi=1`), `shadowRadius` 3.5 (`?shr=2.5`).
- Sáng phố (config.js): look.exposure 0.97 -> 1.3, sun 3.4 -> 4.1, env 1.1 -> 1.43; auto exposure key -3.3, strength 0.35, ±0.35 EV, lên 2.5 s, xuống 1.5 s. `?ae=0`, `?exp=`.
- Hồ (water.js): waterColor 0x648682, uTint (0.78,0.86,0.88), uRefMax 0.5, uBody 1.05, sun 0xfff4ea. `?lk=0` = cũ. lakeN: game (163,170,161) b/r 0.99 -> (176,186,189) 1.07; ảnh thật (164,178,176) 1.07.
- Ảnh so: web/_shots/quick_1228/cmp/ (embankE/embankW/hangbai cũ|mới, light_cur_A_B.jpg, water2.jpg).
- Ảnh cũ|mới lấy trên bộ tile cũ; bộ tile mới (publish 11:04) chưa chụp lại so.

## Nền thật hơn (2026-12-30, `?gtex=1`, mặc định TẮT)
- Vỉa hè / nhựa / cỏ: chống lặp, viên lát lại / vỡ / lún, vết nước, dầu, lá, nắp hố ga, mạch hắc ín, vũng sát lề, hạt nhìn gần. Không thêm texture. Chưa đo fps, chưa chạy selftest. Script + cách khôi phục: data/work/t1230_groundtex/README.md.
- 2026-12-30 `?wallx=1` (mặc định tắt): ố bẩn, vết dán, chống lặp cho tường/mái nhà thường (`src/wallwear.js`); chưa đo fps bản hiện tại, chưa chạy selftest. Chi tiết `src/_docs/wallwear.js.md`.
