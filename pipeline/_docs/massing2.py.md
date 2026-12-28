# massing2.py

Cập nhật: 2026-12-23

**Mục đích**: D31 "phá khối hộp" vòng 2 — chiều sâu mặt nhà nhìn từ mặt phố (2 m) tới ~300 m, vẽ thẳng vào lưới CITY (Bldg_). Công tắc `MASS2=0` (biến môi trường) tắt hết = hình như sau vòng 1 (ảnh "trước"). Độc lập với `MASS` (vòng 1).

## Bản đồ
- `ON` — công tắc `MASS2`. `GH` = bảng cao tầng trệt của shader (= `bldg.GHT`, `neardetail.GH`). `FEAT_W` / `CANT_DEP` — trọng số tầng lấn và độ sâu, `bldg.gen_lot` / `plan_mod` đọc.
- `_box(S, P, t, nrm, u0, u1, w0, w1, z0, z1, col, ex, faces)` — hộp trong khung cạnh (u dọc tường, w ra ngoài, z lên), chỉ vẽ các mặt được liệt kê (f/k/l/r/t/b, 2 tam giác/mặt).
- `city_balconies(S, lot, BG)` — nhà ống biến thể ban công (fvar > 0,7): sàn đúc dày 16 cm + gờ nhỏ giọt 7 cm ở mép + mặt dưới tối; lan can: sắt 50 % (tay vịn + cột 1,8 m/cái + tay vịn hai bên), tường lửng trát kín 30 %, tường thấp 0,35–0,55 m + sắt 20 %. Tầng và đoạn chạy giống hệt `neardetail.slab_balcony` (floors_of, runs_of, u0 = max(ua, 0,15)…). `_cbal` do `plan_balconies` đặt TRƯỚC khi vẽ tường (`{d, kind, bars, z0, top, iron, up, rail}`, None khi không có); `cb_bit(lot, kind, L)` = `CB_BIT` 32 cộng vào `_BA.y` của tường mặt tiền có ban công (shader bỏ ban công sơn).
- `REC`, `pick_recess(lot, info, grid)` — chọn 1 cạnh mặt tiền dài nhất, hở hoàn toàn ở tầng trệt: nhà ống 45 % lùi 0,3–1,2 m, nhà cũ 35 % 0,3–0,8, tập thể 25 % 0,6–1,5, nhà Pháp 40 % hiên vòm 1,8–2,8 m, nhà hiện đại 50 % hàng cột 1,0–2,5 m. Ghi `lot["_rec"] = {i, r, pw, hr, u0, u1, cols, arch}` (luôn đặt).
- `recess_wall(...)` — phần tầng trệt (0..hr) của một mảnh tường: trụ ở hai đầu trên mép mặt tiền (K_TRIM), tường cửa hàng lùi r ở giữa (giữ `ex` của cạnh → hợp đồng POI `_BA.z` giữ nguyên, shader vẫn vẽ dải cửa hàng).
- `recess_extras(S, lot, e, rec, col)` — trần hốc (tối), nền lát ở 0,16 m (bằng dải vỉa hè nâng), hai má, cột ở ranh gian (theo `wlayout.bay_width`, cách ≥ 2,4 m; hiện đại ~5,5 m); nhà Pháp: vòm cuốn 6 đoạn giữa các trụ (mặt trước + mặt dưới vòm).
- `cant_trim(...)` — gọi cuối `bldg.box_out` (tầng lấn + hộp ban công kín): dầm mép thòng 15 cm dưới mép ngoài + vạch sàn 6 cm ở mỗi tầng trên mặt hộp.
- `modern_depth(S, lot, edges, zlo, zhi)` — nhà hiện đại ≥ 3 tầng, chỉ cạnh mặt tiền ≥ 4 m: lam đứng 34 % (dày 7–14 cm, sâu 25–50 cm, mỗi 1–2 gian), lưới trụ 26 % (trụ 30–45 cm mỗi 2–3 gian), lam ngang che nắng 22 % (sâu 0,5–0,85 m mỗi tầng), không 18 %; nhà < 5 tầng thêm dải tường sàn (spandrel) vì `tower_bands` chỉ làm ≥ 5 tầng. Gọi cả cho phần đỉnh lùi (`bldg.crown`).

## Vì sao như vậy
- Dòng rng riêng `seed*1000 + 3201/3301/3401` → các dòng cũ không dịch. `_feat` (tầng lấn) vẫn 1 lần rút từ dòng `+4242`; `plan_mod` vẫn cùng số lần rút từ `+4243` (chỉ đổi khoảng độ sâu).
- Mọi hình mới là `bfacade` kind `K_TRIM` (shader tô phẳng, không vẽ cửa sổ), trừ tường cửa hàng lùi giữ `ex` cạnh. Không vật liệu/thuộc tính mới.
- Chống chồng hình với near detail: city vẽ sàn + khung lan can, near chỉ vẽ con tiện sắt (`neardetail.bal_bars`, đọc `_cbal`); cửa/cửa cuốn tầng trệt của near lùi theo `_rec` (`neardetail.mod_offset`). Phần near do agent props sửa (đã gửi diff qua main 2026-12-23). Shader còn vẽ sàn/lan can sơn trên tường của lô fvar > 0,7: agent tường (buildingmat.js) sẽ tắt cho nhà ống.

## Liên quan
bldg.py (gọi: `lot_walls`, `box_out`, `plan_mod`, `gen_lot`, `crown`; truyền chính nó qua `BG_SELF`), wlayout.py (`bay_width`), neardetail.py (đọc `_cbal`, `_rec`), web/src/buildingmat.js (sàn sơn). Hợp đồng: pipeline/README.md "Phá khối hộp vòng 2: chiều sâu mặt phố (2026-12-23)".

## Được dùng bởi
bldg.py

**2026-12-24 (xe máy + kính + cây ship): **`import modernfacade as MF`; `modern_depth` gọi `MF.facade(...)`: khối thấp (<3 tầng, không `whole`) gọi không có skip; khối >= 3 tầng gọi ngay sau khi chọn `every` với `skip_every=every` khi var là fins/grid. rng riêng của MF (seed*1000+3501) nên dãy rr của massing2 không đổi.
