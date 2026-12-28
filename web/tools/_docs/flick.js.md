# flick.js (tools)
Eval cho `shot.mjs`: camera đứng yên, đọc lại N khung (`readPixels`) rồi so khung liên tiếp, in % điểm ảnh đổi (ngưỡng kênh `fth`, mặc định 10), cả lag-2 (khung N so N-2: nếu lag-2 ~0 mà lag-1 lớn = lật xen kẽ), lưới 40x24 nơi đổi nhiều, và (`dump=<bước>`) ảnh PNG hiệu x6.
Tham số URL: `fn` số khung (40), `fx` danh sách bước cộng dồn: base,nowind,nograin,nolake,nograss,noao,nogod,nobloom,nodof,noaa,swapfix. Dùng: `node tools/shot.mjs "http://127.0.0.1:PORT/?autostart=1&q=high&cam=fly&x=60&y=25&z=-250&yaw=0&pitch=-10&fx=nowind,nograin,nolake,nograss" "" --eval=@tools/flick.js --fpscap`.
Kết quả mẫu (fly 60,25,-250, 30 khung, gió/hạt/hồ/cỏ tắt): Thấp 11,79 % -> 0,27 %, Cao 9,89 % -> 0,28 % (còn lại là chim vỗ cánh). `?parity=0` = hành vi cũ.
