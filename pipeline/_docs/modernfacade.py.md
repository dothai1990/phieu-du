# modernfacade.py

Cập nhật: 2026-12-24

**Mục đích**: nhà hiện đại (typ 3) có chiều sâu thật ở mặt kính (lưới city, bfacade kind K_TRIM, tô bằng màu đỉnh): đố dọc nhôm sâu 8–14 cm, thanh ngang ở bậu + đầu dải kính, bậu cửa lỗ, khung cửa kính tầng trệt (chân 0,5 m, thanh ngang đầu, đố 10 cm), mái sảnh đúc có 2 thanh treo, vách che thiết bị trên mái (khung + 4 thanh lam). Không vật liệu / thuộc tính mới. `MODF=0` tắt.

## Bản đồ
- `frac32(seed, k)`: `fract(seed*k)` tính bằng float32 như GPU.
- `system(seed)`: `curtain` (< 0,45) / `ribbon` (< 0,8) / `punched` theo `frac32(seed, 0.53)` — giống hệt shader `web/src/glass.js`.
- `frame_col(seed)`: màu khung theo `frac32(seed, 0.413)` (bạc / xám đậm / đen / đồng) = shader.
- `bays(L)`: số ô + bề rộng ô `L/round(L/1,6)` (= `wlayout.bay_width(3)`, = shader).
- `facade(S, lot, edges, zlo, zhi, skip_k=(), skip_every=0)`: hàm chính, trả số tam giác thêm. `skip_every` = bước lam/trụ của `massing2.modern_depth` (var fins/grid) để không đặt đố trùng chỗ lam. Tầng: `GH=4.4 + i*fh`; dải dưới cửa `fh*0.30` (curtain) / `fh*0.40`; đầu kính `fh-0.18` / `fh-0.35`. Dải cửa (ribbon) dừng thêm đố khi lô vượt `MAX_TRIS=1800`. Bỏ khung tầng trệt + mái sảnh ở cạnh có hàng cột lùi (`lot["_rec"]`).
- `roof_screen(...)`: lô ≥ 5 tầng, mái ≥ 150 m², rộng ≥ 8 m, 65 %: hộp lam lùi vào giữa mái (theo `bldg.obb` của các đỉnh cạnh). Bỏ khi `zlo<0.5` và `lot["_sbH"]` (nhà có thân tháp lùi: vách đặt trên mái tháp).
- Dòng rng riêng `seed*1000+3501`.

## Liên quan
pipeline/massing2.py (`modern_depth` gọi vào — móc đang là đề xuất, xem pipeline/README.md "Nhà hiện đại, mặt kính thật"), pipeline/bldg.py (`obb`, cờ `_sbH` đề xuất), web/src/glass.js (cùng công thức), pipeline/wlayout.py.

## Được dùng bởi
pipeline/massing2.py (sau khi áp móc). Thử không Blender: `data/work/glass/smoke_mf.py` (vá móc tạm bằng monkeypatch).

## Ghi chú
Số đo (smoke, fan tess): tile 0_-3 Bldg 35 672 → 36 006 (+0,9 %), tile -1_-3 +2 806 tam giác (~+6 %). Tất định (PYTHONHASHSEED=0, băm in ra giống nhau giữa 2 lần chạy).
