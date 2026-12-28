# contactshadow.js

Cập nhật: 2026-12-23

Bóng tiếp xúc trên màn hình (Cao / Tối đa): từ mỗi điểm ảnh đi một tia ngắn (`dist` m) về phía mặt trời trong bộ đệm độ sâu; gặp bề mặt chắn thì tối đi. Bù chỗ bản đồ bóng nắng quá thô ở vài cm đầu: điều hòa, biển hiệu, bó vỉa, chân chim chạm hẳn vào mặt đỡ. Xa hơn `fade` m thì tắt dần (bản đồ bóng đủ).

## Bản đồ
- `ContactShadowPass(depthTexture, camera, sunDir, o)`: pass hậu kỳ, 2 bước. (1) vẽ hệ số bóng vào target riêng (`scale` x khung, 8 bit) chỉ từ depth: dựng pháp tuyến từ depth (mỗi trục lấy điểm láng giềng cùng mặt), bỏ qua mặt quay lưng nắng (đã tối sẵn), đi `steps` bước có lệch ngẫu nhiên theo khung (TAA làm mịn nhiễu), gặp bề mặt trước tia trong khoảng `thick` m thì che; điểm chạm càng gần càng tối (sắc ở chỗ chạm, nhạt dần ra xa). (2) nhân màu khung với hệ số đó (`1 - strength`).
- `setOptions(o)`: đổi số mà không tạo lại (đổi `steps` thì dịch lại shader 1 lần).
- Không bao giờ đọc depth của target đang gắn framebuffer (tránh feedback loop), giống `GodRaysPass`.

## Liên quan
- nearfx.js: tạo, chèn ngay sau GTAO, bật/tắt theo mức (`contactShadows` trong `NEAR_DEFAULTS` / `CFG.quality.<q>`), `?cs=0|1`.
- stage.js: cung cấp depth của `composer.renderTarget2`, `sunDir`, camera.

## Được dùng bởi
- nearfx.js

## Ghi chú
- Là pass sau chiếu sáng nên làm tối cả phần ánh sáng trời ở chỗ bị che, không riêng nắng; `strength` 0,5–0,55 xấp xỉ phần nắng trong ánh sáng mặt đứng nắng. Ở vùng đã có bóng bản đồ, có thể tối thêm một chút (giống AO).
