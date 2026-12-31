# facadeatlas.js

Cập nhật: 2026-12-21

**Mục đích**: nạp atlas cửa thật (`web/assets/facade_atlas/`: albedo 4096/2k, normal 2048, `meta.json`) và đưa vào shader nhà (`buildingmat.js`) + vật liệu `M_facadeAtlas` của near-detail. Không có atlas / `?atlas=0` -> cửa vẽ thủ tục như cũ.

## Bản đồ
- `initFacadeAtlas(stage, baseUrl, manifest)`: đọc `meta.json`, dựng `uATM` (DataTexture float: mỗi ô 3 hàng RGBA = rect uv | tỉ lệ + kính | có kính, đèn), đếm ô theo loại (`uCntA/uCntB`: tube, french, door, shop | balcony, modern), nạp albedo 2k (Thấp) / 4k (Cao, Tối đa), normal từ Cao. Trả `{ meta, credits }` hoặc null.
- `useAtlasOnNear(root)`: gắn albedo vào `M_facadeAtlas` (near-detail), thêm kính phản chiếu (`NEAR_GLASS`) và khử sáng (de-light) trong `onBeforeCompile`; khóa cache `facadeAtlasNear-v2`.
- `atlasCredits(meta)`: dòng ghi công (CC BY / BY-SA) cho màn credits.
- `applyQuality()`: chọn kích thước albedo + bật normal theo mức chất lượng.

## Liên quan
- web/src/buildingmat.js — qua: uniform `uAT/uATN/uATM/uATOn/uATNOn/uCntA/uCntB` (`atlasUniforms`).
- web/src/main.js — gọi `initFacadeAtlas` sau khi nạp assets, `useAtlasOnNear(near.root)`, ghi công.
- pipeline/facade_atlas/ + web/assets/facade_atlas/meta.json — qua: dữ liệu atlas (hợp đồng ở pipeline/facade_atlas/README).
- pipeline (bước C) — qua: vật liệu `M_facadeAtlas` + quad uv = rect của ô (góc trên-trái, không lật).

## Được dùng bởi
main.js, buildingmat.js (uniform).

## Ghi chú
- Lỗi trắng màn hình (2026-12-18): shader atlas inline 8 lần `atWin` -> driver biên dịch >20 s -> watchdog GPU của Chrome hủy context (log "Shader Error 1282 VALIDATE_STATUS", sau đó mọi chương trình hỏng). Sửa: cuối `facade()` mới lấy mẫu atlas, chỉ 2 chỗ (ô A: cửa sổ hoặc panel; ô B: ban công). Chẩn đoán: `?glsldebug=1` (log mất context + thời gian compile), `?atcode=<bitmask>` tắt từng chỗ lấy mẫu, `?atn=0`, `?gr=0`.
- Kích thước thật (không co theo crop ảnh): tube <= 1.4x2.0 m, French <= 1.3x2.6, cửa <= 1.2x2.4, kính hiện đại <= 2.4x2.2 (`atWin`).

- 2026-12-19: meta.json v2 (ô cắt sát + `swatches`, bỏ qua). Albedo nạp = `albedo_delit(_2k).jpg` (tên từ manifest `files.albedoDelit/albedoDelit2k`), `uATDelight`=0 và near không còn khử sáng trong `onBeforeCompile` (khóa cache `facadeAtlasNear-v3d`). `?atraw=1` -> ảnh gốc + khử sáng (khóa `...v3r`). COLOR_0 của near nhân qua `color_fragment` (vật liệu có `vertexColors`).


## Ghi chú 2026-12-19
- Cửa near (`M_facadeAtlas`) CHỈ khử sáng trong shader khi `?atraw=1`; mặc định atlas đã khử sáng (`albedo_delit*`) nên không khử lần hai (lỗi review Opus). Cache key `facadeAtlasNear-v4`. Nhận cả khóa camelCase (manifest) lẫn snake_case (meta.json) cho tên file.

- 2026-12-21: NO_TEXT thêm sf068a (ma-nơ-canh), sf069a/b (tranh dân gian) — D25 không lộ ngành nghề.
- 2026-12-21: danh sách ô loại trừ đọc từ meta.json `exclude` (dùng chung với pipeline winunit); `NO_TEXT_FALLBACK` chỉ cho meta cũ.

- 2026-12-23 phòng sau kính: `useAtlasOnNear` chèn `INT_DECL` (common) + `INT_NEAR` (sau map_fragment) + `gIntEm` (phát sáng); `NEAR_GLASS` lấy `max(gmA, gIntW*0.85)` làm trọng số phản chiếu Fresnel; `initFacadeAtlas` gọi `setInteriorSwatches(meta)` + `setInteriorQuality(q)` (cả khi đổi chất lượng). Khóa cache thêm `i1`. Xem `_docs/interior.js.md`.

- 2026-12-30: `useAtlasOnNear` gọi `patchNearGlass(root)` (`?glass2=1`, vật liệu `M_glass`); `?glass2=1` thay `NEAR_GLASS` bằng `G2_NEAR_REFL`; `?winsoft=1` thêm sơn loang/vệt bẩn + pháp tuyến gợn cho `M_facadeAtlas`. Cache key thêm `w`/`g`. Mã GLSL ở web/src/glass.js.
