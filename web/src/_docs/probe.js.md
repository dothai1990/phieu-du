# probe.js

Cập nhật: 2026-12-19

Hàm dò cảnh dùng cho tự kiểm và camera debug (không thuộc logic game).

## Bản đồ
- scanFlat(world, pred, opts): quét lưới tìm điểm phẳng, mặt hướng lên, mesh thỏa pred
- underName(mesh, name): mesh hoặc tổ tiên có tên đó
- nodePos(scene, name): vị trí thế giới của node
- pickStreet(world, wallDist): điểm đường ven hồ cách mặt tiền Bldg_ ~6 m, trả {x,y,z,yaw}

## Liên quan
- world.js (raycast, groundBelow)

## Được dùng bởi
- main.js (cam=thaprua|thehuc|street), selftest.js
