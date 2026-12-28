# grass.js

Cập nhật: 2026-12-19

Cỏ 3D thật: các bụi cỏ (mỗi bụi 4–8 lá cỏ) vẽ bằng GPU instancing, chỉ mọc trên mặt cỏ, chia ô theo khoảng cách. Không va chạm (không vào BVH), nhận bóng + AO, không đổ bóng.

## Bản đồ
- `LAYERS`: 4 lớp. `near` (ô 8 m, cách 0,13 m, cao 6–16 cm, hiện 0–12 m), `mid` (ô 16 m, 10–25 cm, 4–31 m), `far` (ô 32 m, 16–38 cm, 16–66 m), `reed` (chỉ trên đảo `ThapRua_*`/`DenNgocSon_*`, cao 45–100 cm, sát mép đảo + các cụm rải trong đảo). Mỗi lớp: `href` (chiều cao hình mẫu), `spread`, `width`, `fade` = [vào từ, vào hết, ra từ, ra hết] (m), `pal` 3 màu tuyến tính (xanh đậm, vàng-xanh, khô).
- `VERT_BEGIN` (GLSL): fade theo khoảng cách camera + thưa dần theo `seed` (lá biến mất từ từ, không "bật"), bớt cỏ ở mảng đất trần (`grassMacro` từ groundmat.js), gió (`uTime`, sin hai tần số, uốn theo t²), màu theo seed/khô/ẩm gần hồ (đọc `uWet`), tối ở gốc sáng ở ngọn, pháp tuyến hướng lên + nghiêng theo mặt lá hướng nắng (hai mặt cùng một pháp tuyến để mặt sau không đen). Fragment: thêm ánh xuyên sáng khi nhìn ngược nắng (`uGlow`), giảm phản xạ (`uSpecK`).
- `GrassSystem.setSurfaces(grassMeshes, coverMeshes)`: gom tam giác cỏ (pháp tuyến lên), chỉ mục lưới 16 m; với mesh đảo tính các cạnh biên (cạnh chỉ 1 tam giác) để biết khoảng cách tới mép; gom "tam giác che" (đường, vỉa hè, bệ tháp, kè: mặt hướng lên, thấp hơn 2,2 m, nằm ô có cỏ).
- `_build(L, ci, cj)`: rải điểm bằng lưới có nhiễu cố định theo toạ độ thế giới (`hash2`) nên chạy lại ra y hệt; điểm bị bỏ nếu có tam giác che (`_covered`, không dùng raycast) hoặc ngoài vùng; `reed`: mật độ = max(gần mép, cụm) và cao hơn sát mép. Tạo `InstancedBufferGeometry` (iPos, iP = [hệ số cao, góc quay, seed, vùng]) + bounding sphere thủ công để culling hoạt động.
- `update(camera, dt, budgetMs)`: mỗi khi camera đi >1 m xếp hàng ô cần dựng (gần trước), dựng tối đa `budgetMs` (3 ms) mỗi khung, bỏ ô quá xa; `prime()` dựng hết ngay (gọi sau khi vào cảnh). `setQuality('low')`: khoảng cách rải x1,5 (mật độ ~1/2,2), tầm nhìn x0,8.

## Liên quan
- groundmat.js (GLSL nhiễu `NOISE_GLSL`, `GROUND.uniforms.uWet` = trường khoảng cách tới hồ)
- main.js (tạo, `setSurfaces` sau khi cảnh + va chạm có; `update` mỗi khung; `?grass=0` tắt), stage.js (`stage.grassRoot`: GTAO bỏ nhóm này khỏi lần vẽ pháp tuyến vì MeshNormalMaterial không vẽ được instancing), water.js (`lake.reflectionHide` có nhóm cỏ để phản chiếu không vẽ lại)
- three-mesh-bvh không dùng ở đây (cố ý: không raycast)

## Được dùng bởi
main.js

## Ghi chú
- Chi phí: q=low ~20–25k bụi trong tầm nhìn khi đứng giữa bãi cỏ, q=high gấp ~2. Muốn nhẹ hơn: tăng `spacing` hoặc giảm `nb`/`range` trong `LAYERS`.
- Thêm bề mặt cỏ mới: chỉ cần vật liệu có tên chứa "grass" (không phân biệt hoa thường); mesh đảo muốn có sậy thì tên bắt đầu bằng `ThapRua_`/`DenNgocSon_` (xem regex trong main.js).

- 2026-12-18 (D22): setQuality(max) đọc `CFG.quality.max.grass`: mật độ x2 (khoảng cách / căn 2), tầm x1,5; chia chunk giữ nguyên (cap 14000 tuft/chunk vẫn đủ).

## W1b
Cập nhật: 2026-12-21
- D18 W1b: tam giác cỏ/che theo từng "store" (`__static` = landmarks + features, mỗi tile 1 store). `queueTile(key, grassMeshes, coverMeshes, rect)` (index trong `update`, vài ms/khung), `removeTile(key)` bỏ store + các chunk lá chạm hộp của tile. `setSurfaces(g, c, allCover)`: stream dùng `allCover=true` (kè hồ che cỏ của tile). Che của tile: gần cỏ của tile (±1 ô 16 m) hoặc trong 12 m quanh mép tile. v1 chỉ có store tĩnh, kết quả không đổi.
