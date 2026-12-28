# treestate.js (tools)
Eval cho `shot.mjs`: in số mesh cây visible + tổng instanceCount lúc BẮT ĐẦU và CUỐI mỗi `stage.render()` (8 khung). Bắt đầu = trạng thái pass đổ bóng nhìn thấy; nếu đầu khung = 0 mà cuối > 0 thì cây không vào shadow map (do ctl đặt 0 ở pass AO).
