# massing.py

Cập nhật: 2026-12-31

**Mục đích**: D31 "phá khối hộp" cho nhà vùng xa, vẽ thẳng vào lưới CITY (Bldg_) nên thấy được ở 50–300 m, không chỉ gần camera. Công tắc `MASS=0` (biến môi trường) tắt hết, dùng để dựng ảnh "trước".

## Bản đồ
- `ON` — công tắc `MASS`.
- `lot_height(b, typ, k, npieces, at)` — gọi trong `bldg.make_lots`: nhà ống thuộc một hình nhà có chiều cao theo dữ liệu (google/gba/osm) và ≥ 2 lô thì mỗi lô lệch tầng −1/0/+1/+2 (26/44/24/6 %, trung bình ≈ 0); nhà ống + nhà cũ thêm lệch −0,2..+0,3 m. Dòng rng `id*131 + k*7919 + 3101`.
- `expand(ring, offs)` — đẩy từng cạnh đa giác lồi ra ngoài `offs[i]` m (ngoài = bên phải a→b như `lot_walls`).
- `roof_pitched(S, lot, rtype, col, slope, hip, H, rng, BG, raised=0)` — mái dốc có chìa: đầu hồi chìa 0,22–0,48 m (tường hồi vẫn ở mép tường), mái hai bên / mái chóp chỉ chìa khi không cạnh nào là tường chung (tránh khe hở ở đường chung); vẽ thêm mặt dưới (tối hơn, `SOFFIT`).
- `tum(S, lot, H, rng, BG)` — tầng tum sau mái bằng nhà ống, sân thượng phía trước; rộng/sâu/cao riêng; mái bằng có gờ chìa (hộp dày 12 cm) hoặc mái tôn một dốc chìa 25–55 cm; tường trước kiểu `K_FRONT` (shader vẽ cửa sổ), còn lại `STYLE_UTIL`. Ghi `lot["room"]`, `lot["occ"]` (neardetail vẽ cửa ra sân thượng, rooftop tránh chỗ).
- `raised_ton(...)` — mái tôn chống nóng: sàn bê tông + lan can thấp, mái tôn trên cột 0,8–1,4 m, hồi để hở (nhìn xuyên qua); ghi `lot["_raised"]` (roofedge bỏ máng/tôn chìa).
- `posts`, `_wq` (tường hình thang dưới mái một dốc), `_slab`.

## Vì sao dòng rng riêng
Mọi dòng cũ (`seed*1000+5` mái, `+991` near, `+6101` roofedge, rooftop) giữ nguyên số lần rút → phần khác của nhà không đổi khi bật/tắt; `MASS=0` cho đúng hình cũ.

## Liên quan
bldg.py (gọi: `make_lots`, `lot_roof`, `tube_flat_roof`; truyền chính nó qua `BG_SELF`), roofedge.py (`_raised`), neardetail.py (`room_details` theo `lot["room"]`), rooftop.py (`occ`), preview_massing.py (ảnh trước/sau). Hợp đồng: pipeline/README.md "Phá khối hộp (D31, 2026-12-23)". Không vật liệu/thuộc tính mới.

## Được dùng bởi
bldg.py

## Mái thật (2026-12-31)
`tum`: màu nắp tum lấy màu quan sát khi lô có `_obs` (`roofobs.col`, mặc định tắt).
