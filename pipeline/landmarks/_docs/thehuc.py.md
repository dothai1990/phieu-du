# thehuc.py

Cập nhật: 2026-12-19

Cầu Thê Húc, Đắc Nguyệt Lâu và cổng đầu cầu phía bờ dựng theo ảnh Commons (`docs/research/thehuc.md`). Build_landmarks chỉ gọi 3 hàm; hệ tọa độ bám theo Builder của từng gốc (`CauTheHuc`: +x từ bờ ra đảo, y trái, z lên).

## Bản đồ
- Hằng số: `ZEND` 0,36 (mặt cầu hai đầu = sàn cổng đảo), `RISE` 1,45 (vồng), `HW` 1,6 (nửa bề rộng giữa lan can), `NBENT` 16 cặp cột, `SPLAY` 7°.
- `mats`: tạo vật liệu riêng (`M_HucRed`, `M_HucDeck`, `M_HucFoot`, `M_Gate*`, ...) từ texture thủ tục `thehuc_tex`.
- `quad` (mặt có UV riêng; vật liệu ảnh), `beam` (hộp nghiêng theo mặt phẳng xz), `lotus_cap` (mũ đèn lồng), `curl` (đầu đao cuộn), `zd` (độ cao mặt cầu).
- `build_bridge`: mặt ván dọc (dải UV theo chiều dài cung), mặt dưới, `CauTheHuc_DeckCollider` (24 đoạn hộp mỏng liên tục), xà (2 xà ngoài đỏ + 2 xà trong), 16 bộ: xà ngang, khối đỡ, cột tròn nghiêng 7° + ống bê tông chân (`M_HucFoot`), đèn pha; lan can: cột đại + mũ, 2 cột nhỏ/nhịp, tay vịn bản rộng, chữ X, ván đáy, nhịp 0/7/14 là tấm đặc chữ vàng (`ep`, `verify`), thanh chống đầu cầu; bậc đá hai đầu.
- `holed_panel` (tấm có lỗ tròn, UV riêng), `ring_tube` (lòng cửa sổ tròn).
- `dac_nguyet_lau`: sân, thân cổng + lối cuốn tròn, dải gờ, câu đối, ô xanh phượng + cửa sổ tròn viền trắng, 2 cột đồng trụ + hoa sen, hai mái (Builder.roof) + băng bảng đỏ + đầu đao, cánh tường + tranh đắp + cột cuối, lan can đá. Tâm cổng cách đầu cầu 2,8 m.
- `dai_nghien`: cổng đá xám bờ, bảng trắng, cột đồng trụ, tường ô vuông, nghiên đá + 3 ếch trên đỉnh, chòi bán vé.

## Liên quan
- `thehuc_tex.py`, `bl_common.py` (Builder, `round_arch`, `mat`), `build_landmarks.py` (gọi), `thehuc_preview.py` (ảnh kiểm), `thehuc_cmp.py` (ghép ảnh thật | ảnh dựng).
- `web/src/selftest.js`, `main.js` (cam=thehuc) dò mặt cầu theo tên node `CauTheHuc*`; `CauTheHuc_DeckCollider` là sàn vô hình.

## Được dùng bởi
- `build_landmarks.build_the_huc` / `build_ngoc_son` / `build_thap_but`; `web/assets/landmarks.glb`.
