# bounds.js

Cập nhật: 2026-12-21

Hình dạng vùng bay (D27 hình chữ nhật, D18 S3 mặt nạ tile). Cùng giao diện cho player.js: `dist(x,z)` (m, âm = ngoài), `sides(x,z,cb)` (gọi cb(dist,nx,nz) cho biên gần chim), `clamp(p)`, `x0,x1,z0,z1` (hộp bao).

## Bản đồ
- `RectBounds`: hộp {x0,x1,z0,z1} (v1, bbox manifest thụt 60 m).
- `TileMaskBounds(tiles, tile, inset)`: tile = `region.tiles` (rect); `_nearest` dò 3x3 tile quanh điểm, tile chưa dựng gần nhất (khoảng cách tới rect, pháp tuyến hướng tới nó; ở trong tile chưa dựng thì hướng về tâm nó); `dist` = d - inset; `clamp` đẩy ra theo pháp tuyến hoặc ra khỏi tile qua cạnh gần nhất.

## Liên quan
player.js (`setBounds` bọc hình chữ nhật thường bằng RectBounds), main.js (tạo mặt nạ từ region), streamtest.js (`bound-mask`).

## Được dùng bởi
player.js, main.js, streamtest.js.

## Cắt theo bbox dữ liệu (2026-12-21)
- `TileMaskBounds(tiles, tile, inset, clip)`: `clip` = {x0,x1,z0,z1} vùng dữ liệu thật (main.js lấy từ `region.bbox` + `region.origin` qua `boundsFromManifest(..., 0)`). Lưới tile 200 m thò ra ngoài dữ liệu ở rìa (ha-noi: đông ~117 m, nam ~130 m không có đất) nên vùng bay còn bị giữ cách `clip` `inset` m (luật D27): `dist = min(khoảng cách tile chưa dựng, khoảng cách tới clip)`, `sides` gọi thêm 4 cạnh clip, `clamp` kẹp vào clip rồi đẩy khỏi tile chưa dựng; `x0..z1` = giao của hai hình. ha-noi: x -667..563, z -682..748 (như v1). Khi pipeline tạo đất đủ tile (S4/S5) thì cập nhật `region.bbox` là biên tự nới theo.
