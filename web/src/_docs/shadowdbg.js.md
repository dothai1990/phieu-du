# shadowdbg.js

Cập nhật: 2026-12-24

## Làm gì
Công cụ soi bản đồ bóng nắng, chỉ chạy khi URL có `?shadowmapdbg=`. Không có cờ thì không làm gì (không tốn gì).

## Cờ URL
| Cờ | Ý nghĩa |
|---|---|
| `shadowmapdbg=1` | Vẽ mọi bản đồ bóng nắng (Cao: 1, Tối đa: mỗi tầng CSM 1) thành dải ô vuông góc dưới trái. Độ sâu = dải xám 6 m, viền cam ở chỗ độ sâu nhảy, tím = không có gì |
| `shadowmapdbg=N` (N>1) | Phóng N lần vào giữa bản đồ (giữa = vị trí camera/chim) để xem lỗ giữa lá |
| `smramp=lo,hi` | Tô màu theo độ sâu tính bằng mét từ đèn: xanh dương (gần đèn) → đỏ (xa). Gợi ý `380,480` (đèn cách tâm 420 m) |
| `smbox=x,z[,h]` | Thêm cột đỏ thử 0,6 m (cao h, mặc định 12) làm vật đổ bóng thường, để tách lỗi vật đổ bóng với lỗi vật nhận bóng |
| `smov=0` | Lượt vẽ có override (GTAO) giữ bản đồ của lượt chính |

`window.__shadowMapDbg` = `{ seq, lights }`: `seq` = 8 lần vẽ bản đồ bóng gần nhất (camera nào, bao nhiêu mesh/instance cây), `lights` = tâm, hướng, near/far, cỡ, bias của từng đèn.

## Cách làm
- Bọc `renderer.render` và `renderer.shadowMap.render`. Sau lượt vẽ ra màn hình, tắt so sánh phần cứng của DepthTexture, vẽ ô, rồi bật lại.
- Cài từ `trees.js` (`installShadowMapDebug(renderer)` trong init).

## Dùng thế nào
`sh data/work/treeshadow2/run.sh <thư mục tuyệt đối> "tag|q=high&x=128&y=2.5&z=40&yaw=0&pitch=-3&shadowmapdbg=1&smramp=380,480"` (giữ khoá GPU, tự bật/tắt server). Biến `EV` = biểu thức JS in ra (`EV=@file.js` để chạy file, vd `data/work/treeshadow2/sun0.js` tắt nắng).

## Liên kết
- Được dùng bởi: `web/src/trees.js` (gọi khi init).
- Dùng: three `WebGLShadowMap`, `light.shadow.map.depthTexture`.
- Kết quả đợt bóng cây: `web/README.md` mục "Bóng cây (2026-12-24)".
