# buildingmat.js

Cập nhật: 2026-12-19 (luật cửa vẽ kind 1, xem cuối file; vòng "thật hơn 1–4": làm cũ, AO, chi tiết gần, đồ mái)

**Mục đích**: shader vẽ mặt tiền + mái nhà vùng xa bằng toán (không texture) cho vật liệu `M_bfacade` / `M_broof` do `pipeline/bldg.py` xuất. Mỗi lô khác nhau nhờ `seed`, kiểu nhà, loại tường, cao tầng trong thuộc tính đỉnh.

## Bản đồ
- `patchBuildingMaterials(root, stage)`: gọi trong main.js sau `prepareStatic`, trước `mergeTiles`; vá `onBeforeCompile` (thêm attribute `_ba`, `_bl`, varying uv/ba; thay `map_fragment`, bỏ `color_fragment`, làm bóng kính qua `roughnessFactor`); `stage.onQuality` đặt uniform `uBQ` (0 thấp, 1 cao, 2 tối đa: chuồng cọp, đồ phơi, chữ biển, cửa chớp lá sách chỉ khi ≥ 1).
- GLSL `facade()`: tường hông thưa; tầng trệt nhà ống/tập thể = cửa cuốn hoặc cửa hàng + biển; kiểu Pháp = cửa cao + chớp xanh + gờ + trụ; hiện đại = dải kính; ống/cũ/tập thể = cửa sổ + khung + rèm + chớp + chuồng cọp + ban công + máy lạnh/cây/đồ phơi. `roofCol()`: bằng (vết ố + đồ vật), tôn (sóng, mối nối, rỉ), ngói (hàng + rêu), vườn.
- Chi tiết tự tan thành màu trung bình theo `fwidth(uv)`.

## Liên quan
pipeline/bldg.py (hợp đồng thuộc tính + mã kiểu), pipeline/build_city.py (xuất `_ba`/`_bl` bằng `export_attributes`), assets.js (`mergeTiles` giữ `_ba/_bl` ở tile vẽ, bỏ ở mesh va chạm), main.js.

## Được dùng bởi
main.js

## Ghi chú
glTF xuất `v' = 1 - v` nên vertex shader dùng `vec2(uv.x, 1.0 - uv.y)` (lỗi lần đầu: mọi tường bị coi là tầng trệt, mất cửa sổ). Khóa cache chương trình `bldg-<loại>-v2`. Màu tường/mái dùng nguyên `COLOR_0` (chưa giảm bão hòa: việc của vòng sau cùng ố bẩn/AO hẻm/hình 3D gần). Tường hông/sau: cửa sổ thưa có khung + kính + (20%) chớp xanh.

## Vòng 1–4 (2026-12-18)
- **Làm cũ** (`weatherWall`, `wxK`, `roofBase`): màu tường giảm bão hòa ~32–46% về xám-nâu ấm (lô cũ nặng hơn, hiện đại nhẹ: hệ số theo kiểu nhà 1.0 ống / 1.15 nhà cũ / 0.8 Pháp / 0.3 hiện đại / 1.2 tập thể / 0.7 tiện ích, +12% cho tường hông); sơn lệch từng tầng (băm theo số tầng + đoạn rộng), vệt nước dưới sàn/bậu cửa, ẩm chân tường, mốc/đen ở góc, bong tróc lộ gạch (viền vữa + gạch xếp hàng, mép răng cưa), biển/cửa chớp phai (`facade()` bọc `facade0`). Mái: bê tông xám cũ + rêu + vết đọng nước, tôn theo hạt giống = đỏ gỉ 42% / xanh lá 28% / xám 14% / nâu gỉ, từng tấm lệch sáng, ngói xỉn + rêu. Chi tiết tự tan theo `fwidth` (xa = màu trung bình `facadeFar`/`roofBase`). `?wx=0` tắt (A/B), `?wx=1.5` đậm hơn.
- **AO bake** (`setupAO(root)`): thuộc tính đỉnh `_AO` (0 kín .. 1 hở; glTF `_AO` -> `_ao`) nhân vào ánh sáng gián tiếp (khuếch tán + phản xạ) và một phần vào nắng trực tiếp (`app.ao.set(độ mạnh, phần nắng, gamma)` hoặc `?aok=&aod=&aog=`). Gọi SAU mọi lần vá vật liệu khác (bọc `onBeforeCompile` + khóa cache `+ao`); mesh dùng chung vật liệu mà thiếu `_ao` được điền 1.0; file không có `_AO` thì không làm gì. `?bao=0` tắt.
- **Vẽ phẳng mờ dần khi có hình thật** (`setNearDetail`, `uNear`/`uNearD` = 85–120 m): chuồng cọp, sàn+lan can ban công, ban công dài tập thể, đồ phơi/cây ban công vẽ phẳng nhân với `gPF = smoothstep(85,120,khoảng cách mắt)`. Đồ lộn xộn vẽ trên mái bê tông/vườn nhân `gRP` (300–450 m) khi có props (`setRoofProps`).
- Khóa cache chương trình `bldg-<loại>-v3`.

## Chỉnh theo góp ý "quá đều" (2026-12-18)
- Cửa sổ lệch nhau: số ô cửa mỗi tầng đổi (+1/−1 theo băm tầng), cỡ/chiều cao/bậu mỗi tầng khác, nhà phố cổ/ống dày hơn và to hơn (ô 2.5 m, cửa ~1.25–1.5 m); một số ô bị xây bịt, thành ô thông gió hoặc lỗ máy lạnh; ~28% cửa khác màu khung; ~13% cửa tối đen (nội thất); cửa cuốn hàng quán cao thấp khác nhau, biển đổi độ cao, lề đổi.
- Bong tróc: ít, mảng lớn méo (domain warp), tập trung ở chân tường, góc và dưới bậu cửa; chỉ ~60% nhà cũ có.
- Mái vườn: bỏ chấm tròn/chậu, thay bằng mảng rêu mềm; đồ vẽ trên mái bê tông thưa hơn.
- `patchRoads(root)` (gọi trong main.js sau mergeTiles, trước setupAO): vật liệu `M_asphalt` giữ độ sáng texture nhưng đổi sang xám trung tính hơi ấm, thêm mảng mòn sáng, vệt dầu tối, nứt, hạt theo toạ độ thế giới; `?road=0` tắt. (Texture nhựa đường trong city.glb là của pipeline; sửa ở web để khỏi đụng pipeline.)

## Cạnh nhà bớt sắc (2026-12-18)
- Thuộc tính `_EL` (dài tường, m; pipeline) -> `vEL`: `L = _EL > 0.5 ? _EL : _bl` (thiếu `_EL` thì dùng `_bl`, không lỗi). `mergeTiles` bỏ `_el` ở mesh va chạm.
- `weatherWall`: mòn mép theo `cd = min(u, L-u)`: vệt bẩn tối trong 0.05–0.6 m, mép góc sáng (vữa mòn) trong 7 cm, mảng sứt vữa/lộ gạch ở góc; vệt chảy dưới mỗi sàn (gồm sàn mái = dưới gờ mái). Mái chưa có mòn mép (uv mái là cục bộ, không có khoảng cách tới mép).
- Bump pháp tuyến cho tường (`wallBump` + dFdx/dFdy, không texture): mỗi tầng trát dày khác nhau, loang bay, hạt vữa mịn; tắt dần theo `fwidth`.
- Biển/cửa cuốn hàng quán bớt tươi (bảng màu mới trong nhánh shop).

## Dữ liệu thật vòng realism 1–4 (2026-12-18, nối xong)
Cập nhật: 2026-12-18
- Đã kiểm trên city.glb thật: 37 tile vẽ có đủ `_ba/_bl/_el/_ao` (AO nằm 0.06..1, `_EL` ≤ 63); mái `_BA` = (seed, loại, độ cũ). `_BA.z` của mái = độ cũ -> `roofBase/roofCol(..., age)`: mái cũ nhạt/tối hơn, nhiều ố/gỉ/rêu hơn; màu tôn lấy từ pipeline (chỉ nhích 35% về bảng gỉ/xanh của shader).
- AO: `uAO` = (độ mạnh, phần nắng, gamma, sàn) mặc định (1, 0.3, 1.2, 0.22); sàn 0.22 để hẻm tối nhưng không đen bệt. `?aok=&aod=&aog=&aof=`.
- Vẽ phẳng tắt đúng chỗ có hình thật: `NearDetail` sinh texture R8 lưới ô 100 m (255 = ô đang vẽ); shader tra theo toạ độ thế giới (`vWXZ`, uniform `uNearG/uNearTex`): `gPF = 1 - ô_đang_vẽ`. Hết cảnh vẽ phẳng + hình thật chồng nhau ở rìa tầm. Nhà cũ (st 1): chuồng cọp vẽ phẳng chỉ tắt ở tầng 1 (pipeline chỉ dựng chuồng tầng 1). Máy lạnh vẽ phẳng cũng theo `gPF`. Đồ vẽ trên mái mờ theo `uRPD` = `RoofProps.paintRange()` (0.8–1.15 × tầm props).
- Mặt phụ (kind 2 gờ/trần/lan can mái, 3 gỗ mái): vữa trơn đã làm cũ, không cửa sổ, không bong tróc, vệt nước nhẹ.
- Bong tróc/ố làm lại theo góp ý "da rằn ri": mảng kéo dọc (noise co giãn 0.2 theo v), warp chủ yếu theo chiều dọc, viền vữa trần sáng hơn nền thay vì xám, thêm mảng ẩm lớn tối dần về chân tường, vệt loang dọc mềm.
- Cửa hàng tầng trệt: cửa cuốn có gân, cửa mở = nền ấm + kệ + hàng màu (đủ 4 màu dịu) + quầy tối + hộp cuốn trên; hàng tự tan khi xa.
- Nhà hiện đại: nhịp kính đều (`L/round(L/1.5)`), một sắc kính cho cả toà, phản chiếu trời loang qua nhiều ô, khung sáng, ô sáng đèn hiếm.
- Khóa cache vẫn `bldg-<loại>-v3` (không đổi uniform bắt buộc: uniform mới được gán trong onBeforeCompile).

- 2026-12-19: uniform `uATDelight` (0 = ảnh atlas đã khử sáng, không nhân khử sáng trong `atWin`; 1 chỉ khi `?atraw=1`). Không thêm lấy mẫu texture.


## Tắt cửa sổ vẽ ở tường hông/sau (Cập nhật: 2026-12-19)
- Luật (pipeline/README.md mục 18-20): trong ô near đang vẽ, cửa SỔ vẽ (không phải cửa đi/cửa hàng) tắt ở kind 0 (như cũ, `gPW`) và ở **kind 1 kiểu 0-4, hàng cửa ≤ tầng 3** (trệt = fi -1, rồi 0..3); tầng 4+ vẫn vẽ. Kiểu 3 kind 0 (kính) vẫn vẽ.
- Mã: main đặt `gPK1` (cờ near × `uNearWin` × kind 1 × kiểu ≤ 4); `facade()` sau khi có `fi` đặt `gPWw = min(gPW, 1 - gPK1*step(fi,3.5))`; `atRun` (chế độ cửa sổ) dùng `gPWw` thay `gPW`. Panel/cửa đi vẫn dùng `gPW` (chỉ kind 0). Không thêm lần lấy mẫu texture; compile `?glsldebug=1` ~4,8 s ở q=high.

## Góc mềm ở xa (Cập nhật: 2026-12-22, vòng "bỏ hoàn hảo", `?soft=0` tắt để so A/B)
- Uniform `uSoft` (mặc định 1, `?soft=<số>` chỉnh mạnh/nhẹ). Khối nằm trong thân `facade` của `patch()` NGAY SAU `mix(cc, facadeFar...)` nên chạy ở mọi khoảng cách (chi tiết mòn mép của `weatherWall` bị `fade` xóa ở xa).
- `cdc = min(u, L-u)` (L = `_EL`, thiếu thì `_BL`); `u > L+0,1` (tường dài hơn 63 m bị cắt `_EL`) không tính là góc. Dải rộng `rS = max(0,28 m, 1,8 điểm ảnh)`: ở xa dải luôn ~2 px nên cạnh nhà có viền tối mềm thay vì cắt thẳng.
- Trong dải: tối ~34 % (AO góc), ngẫu nhiên theo chiều cao (`bn`), mảng sứt sáng hơn trong dải, hạ `gH` (đường bump sẵn có) `0,5*rS*t^2` để pháp tuyến bẻ ở cạnh. Chỉ tường kind 0/1.
- Kind 2 (gờ sàn, mái chìa, nắp lan can): vệt bồ hóng/nước mưa tối tới ~20 %. Mái `M_broof` KHÔNG có khoảng cách tới mép (uv cục bộ) nên chưa làm tối mép mái ở mặt mái; cần thêm thuộc tính từ pipeline (vd `_RE`) nếu muốn. Chỉ ALU, không lấy mẫu texture. Khóa cache `bldg-<loại>-v6`.

## Lớp mặt tiền theo POI (Cập nhật: 2026-12-23)
- `_BA.z = floorH + 8·poi` (pipeline/bldg.py `ex_fh`): main giải `gPC = floor(z/8)`, `fhz = z − 8·gPC` (dùng cho facade + wallBump). Dải cửa hàng (kiểu 0/4): civic = tường trơn + cửa gỗ đôi, không biển; shutter = đóng phần lớn (ảnh atlas cửa cuốn như cũ); glass/office/hotel = kính + khung nhôm (× `gPW`), office kính tối đều 1,1 m, hotel một cửa kính giữa; eatery = nội thất sáng ấm + chấm ghế thấp + mái bạt sọc màu xỉn; glass/office/hotel 1 biển trơn trung tính (không vệt). Chỉ ALU, không lấy mẫu texture mới (giữ luật 2 ô lấy mẫu). `?poidbg=1` lớp băm cho mọi lô, `?poidbg=2..7` ép lớp. Khóa cache `bldg-<loại>-v7`.
- Compile `?glsldebug=1` q=high cam=street (máy đang có agent khác chạy, nhiễu): compileAsync cũ 7,5 s → mới 8,0 / 8,7 s. Ảnh `web/_shots/poi/` (asset hiện tại chưa có bit lớp: cần dựng lại hoặc `?poidbg=1`).

**Cập nhật: 2026-12-23 (sửa theo Opus review)**: mái che sọc vẽ của quán ăn nhân `gPF` → ô có near detail chỉ còn mái che 3D (trước bị 2 mái).

- 2026-12-23 (D31): `setupAO` thêm `_gi` (nảy nắng nướng sẵn) + bóng tiếp giáp chân tường, GLSL lấy từ `gi.js`; khóa chương trình `+ao+gi1`. Mesh dùng vật liệu đã bọc (tile này hoặc tile trước, `userData.aoWrapped`) mà thiếu thuộc tính → `_ao`=1, `_gi`=0 (cùng bố cục cho batch.js). Không thêm chỗ lấy mẫu atlas.

## Vật liệu tường nhìn gần + ban công đúc thật (Cập nhật: 2026-12-23)
- Móc walldetail.js (dòng ghi "walldetail"): import + `wdWatch(U.uBQ)`; `WD_WALL_DECL` trước FACADE, `WD_WALL` sau; `gWPeel = inner` trong weatherWall; `gWM = wdWallMask(col, w)` sau `atFinish` trong facade(); `cc = wdWall(...)` ngay sau `gH = wallBump(...)`; `+ WD_NORMAL` sau khối bump; `+ WD_ROUGH` sau dòng nhám kính; `WD.uniforms` gộp vào uniform. Khóa cache `bldg-<loại>-v7wd`. Không thêm chỗ lấy mẫu atlas (vẫn 2).
- Ban công đúc thật (massing vòng 2): `_BA.y += 32` cho tường của lô có sàn + lan can ban công thật trong city → main giải `gCB = step(31.5, sk); sk -= 32*gCB`; nhánh vẽ sàn/lan can phẳng và ảnh ban công `atPanelB` (điều kiện `fvar > 0.7 && tt < 0.5 && old < 0.5`) thêm `&& gCB < 0.5`. Tile cũ không có bit → vẫn vẽ như trước. Dùng bit thay vì luật khoảng cách / ô near vì sàn thật nằm trong city (thấy ở mọi khoảng cách), `gPF` chỉ phủ near_detail.

## Phòng sau kính (Cập nhật: 2026-12-23, interior.js)
- 7 dòng móc đánh dấu `[interior]`: import, `${INT_DECL}` đầu `FACADE`, `INT_FAR_ATWIN` trong `atWin` (sau `cy = cl.y`), `INT_FAR_STORE` trong `atRun` chế độ cửa sổ, `INT_FAR_APPLY` trong `atFinish` sau khe A (trước khe B ban công), `INT_FAR_VIEW` sau `gDPX/gDPY` ở main, `intU` vào `sh.uniforms`; khóa cache thêm `i1` khi bật.
- Không thêm chỗ lấy mẫu texture (vẫn 2 chỗ atlas). Ở Thấp (lúc tải trang) mọi chuỗi rỗng = shader cũ y nguyên. Chi tiết: `_docs/interior.js.md`.

## Nhà hiện đại mặt kính (Cập nhật: 2026-12-24, glass.js)
- 8 móc ghi `[glass]`: import, `${GLASS_DECL}` trước `facade0`, thân nhánh hiện đại = `${GLASS_MODERN}${GLASS_ROOM}`, `GLASS_TINT` sau `atFinish` trong `facade()`, `GLASS_FAR` (`facadeFar * gFG`) + `GLASS_FARGL` ở lúc mờ xa trong main, `GLASS_NRM` + `GLASS_STREET` trong `GLASS_REFL` (dùng `nG`, `rwG`). Khóa chương trình thêm `g1`. Nhịp kính hiện đại nay `L/round(L/1,6)` (= wlayout, cũ 1,5). Không thêm chỗ lấy mẫu texture; không gọi thêm `intRoom`. Bản trước khi vá: `data/work/glass/buildingmat.orig.js`; vá lại: `python data/work/glass/patch_bm.py <vào> <ra>`. Chi tiết `_docs/glass.js.md`.

## Bộ mặt tiền Pháp + nhà ống hiện đại (Cập nhật: 2026-12-24, frenchfacade.js)
- 10 dòng móc ghi `[facades]`: import; `${FR_DECL}` sau `${GLASS_DECL}`; nhánh Pháp: `${FR_KIT}` sau `vec2 q`, `${FR_AFTER}` sau lời gọi `atPaint` cửa ảnh và sau dòng `gl = win * ...` cửa vẽ tay; `${SH_KIT}` trước phần nhà ống/cũ/tập thể; main: `${FR_MAIN}` ngay sau dòng giải `sty`, `${FR_TONE}` sau `Lw`; `fkU` vào uniform; khóa chương trình thêm `fk1`.
- Mã kiểu 6 (Pháp, dữ liệu thật) / 7 (nhà ống hiện đại) trong 3 bit thấp `_BA.y` → main đổi về 2 / 0 trước mọi phần khác (làm cũ, bump, walldetail, glass, interior, luật kind-1 `gPK1` dùng `sty` sau khi đổi). Hợp đồng POI `_BA.z` và bit CB `_BA.y + 32` không đổi.
- Không thêm chỗ lấy mẫu texture (vẫn 2 chỗ atlas); cửa ảnh Pháp vẫn đúng ô cũ (= wlayout). `?fkit=0` = shader cũ. Bản gốc: `data/work/facades/buildingmat.orig.js`. Chi tiết `_docs/frenchfacade.js.md`.

## [facades] vòng 2 (2026-12-24) <!-- facades-r2 -->
Nhánh Pháp: hai đường cửa (ảnh `atPaint` / thủ tục) nay là `if/else` rồi chung một đuôi (`${{FR_AFTER}}` một lần, rồi trụ/băng/vữa). Kết quả với `fkit=0` không đổi (bậu thủ tục chuyển vào nhánh else, đúng như cũ). `FR_KIT` gọi `frPre(frUpper(...))` trước cửa.

## Cập nhật: 2026-12-25 (main, light_1225): `wrapAO(m)` export
- `setupAO` không tự bọc vật liệu trong vòng lặp nữa. Phần bọc `_ao`/`_gi` (+ `+ao+gi1` vào khoá chương trình) nay nằm trong hàm `export function wrapAO(m)` (bỏ qua nếu `userData.aoWrapped`).
- Lý do: lưới nhóm của ô (batch.js) dùng vật liệu mà không ô nào giữ trong root, nên `setupAO(root)` không thấy để bọc. `materials.js` gọi `wrapAO` khi tạo vật liệu dùng chung.
- Gọi `wrapAO` SAU mọi patch khác của vật liệu, vì nó bọc lại `onBeforeCompile` của chúng.
- Mọi lưới vẽ bằng vật liệu đã bọc phải có `_ao` + `_gi`. Thiếu thì đọc ra 0 và bị tối tới mức sàn `uAO.w`.
- Lớp bẩn tường (`uWx`, `wxDesat` dòng ~421/433/506) chưa đổi. Thử `&wx=0.5` trong `web/_shots/light_1225/ship_check.sh`.

## Cập nhật: 2026-12-28 (main): lớp bẩn tường mặc định 0,5
- `uWx` (dòng 20) mặc định đổi từ 1 sang 0,5. `?wx=1` = bản cũ (bẩn đủ), `?wx=0` = tắt.
- Lý do: ở mức 1, `wxDesat` kéo tường kem/vàng về xám, nhìn như "nhà tập thể cũ" (anh phàn nàn).
- Đo ở web live, phơi sáng tự động bật (`web/_shots/light_1225/rawe`, `wallstats.py`): tường Tràng Tiền có độ bão hoà 0,18 → 0,27 và 0,20 → 0,30. Mặt đường không đổi.
- Bản cũ của file: `data/work/light_1225/live_bak_wx/buildingmat.js`.

## Cập nhật 2026-12-30: móc `?winsoft=1` / `?glass2=1`
- `atRun` chèn `WS_DECL/WS_PRE/WS_PANEL/WS_OUTER/WS_WIN/G2_WIN` (web/src/glass.js); `?glass2=1` thay `GLASS_REFL` bằng `G2_FAR_REFL`. Mặc định tắt, shader không đổi.

## Ố bẩn, vết dán, chống lặp (2026-12-30, `?wallx`)
- 2026-12-30: móc `[wallx]` gọi `wallwear.js` (tường: `wxWall`/`wxBump`/`wxMacro`; mái: `wxRoof`; vật liệu texture: `patchWallTex`). `facade0` đặt vị trí bậu cửa/điều hòa cho vệt nước. Mặc định TẮT, `?wallx=1` bật. Khóa cache `-v8wx0/1`.
