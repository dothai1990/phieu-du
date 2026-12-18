# Hồ Gươm 3D — bồ câu dạo phố (SPEC)

Cập nhật: 2026-12-18 · Trạng thái: v1 đang dựng

Mục tiêu: dựng khu Hồ Gươm (Hà Nội) 3D trong trình duyệt, người chơi điều khiển một con bồ câu bay/đi tự do để ngắm từng chi tiết. Hướng B: dữ liệu mở + sinh chi tiết tự động, miễn phí, không phụ thuộc Google.

## Quyết định (user chốt 2026-12-17)

| # | Quyết định |
|---|---|
| D1 | Chạy trên **trình duyệt, three.js**. three.js để sẵn trong repo (`web/vendor/`), chạy offline, không gọi CDN khi chơi. Mở bằng server tĩnh nội bộ. |
| D2 | Dữ liệu dựng bằng **Blender 4.5.18 LTS portable + BlenderGIS** chạy không giao diện (`blender -b --python`). Script ở `pipeline/`, xuất `.glb` vào `web/assets/`. |
| D3 | Vùng dữ liệu: bbox `21.0215,105.8455,21.0355,105.8585` (S,W,N,E). **v1 chi tiết** = hồ + bờ hồ + công trình biểu tượng + dãy nhà mặt tiền các phố bao quanh hồ (Đinh Tiên Hoàng, Lê Thái Tổ, Hàng Khay, Lò Sũ/Cầu Gỗ đoạn sát hồ). Phần còn lại trong bbox = khối nhà đơn giản có texture tường/mái (nền phố). |
| D4 | Chiều cao nhà: dùng `height`, rồi `building:levels × 3.3 m` nếu có; nếu không có thì đoán theo luật (nhà ống 2–5 tầng, công trình lớn theo diện tích) với seed cố định theo OSM id → mỗi lần dựng ra như nhau. OSM khu này: 7.425 nhà, chỉ 15 có `height`, 158 có `levels` (kiểm 2026-12-17). |
| D5 | Mặt tiền dãy nhà v1: sinh tự động kiểu **nhà ống Hà Nội** (tầng trệt cửa hàng/cửa cuốn, ban công, cửa sổ chớp, mái tôn/ngói, mái che). Texture PBR CC0 từ Poly Haven / ambientCG. Biển hiệu chung chung, **không dùng tên thương hiệu/cửa hàng thật**. |
| D6 | Công trình biểu tượng dựng xấp xỉ bằng Python trong Blender: **Tháp Rùa, cầu Thê Húc, đền Ngọc Sơn (+ Đắc Nguyệt Lâu), Tháp Bút + Đài Nghiên**. Kích thước theo nguồn công khai; số liệu chưa kiểm chứng ghi `verify` trong `docs/research/landmarks.md`. |
| D7 | Nền: mặt đường/vỉa hè/cỏ sinh từ OSM; ảnh vệ tinh Esri World Imagery chỉ dùng cho nền xa (ngoài vùng chi tiết). Ghi nguồn trong game. |
| D8 | Nhân vật: **bồ câu** tự dựng trong Blender (không dùng model ngoài → không lo bản quyền), có hoạt ảnh `Idle`, `Walk`, `Flap`, `Glide`, `Land`. |
| D9 | Điều khiển (PC v1): chuột xoay hướng nhìn, W/S tiến/lùi, A/D rẽ, Space vỗ cánh lên, Shift hạ xuống, chạm mặt phẳng (đất, mái, lan can) là đáp và chuyển sang đi bộ; Space để cất cánh. Camera bám sau, không xuyên tường. |
| D10 | Hình ảnh: bầu trời + mặt trời chiều Hà Nội, bóng đổ (CSM), mặt hồ có phản chiếu và gợn sóng, sương mù xa, tone mapping ACES, cây hàng loạt (instancing; 830 cây OSM + cây công viên bờ hồ). |
| D11 | Hiệu năng: ≥30 fps 1080p trên máy này; tổng asset ≤ 80 MB (nén meshopt/Draco, texture KTX2 hoặc JPEG/WebP). |
| D12 | Chữ trên giao diện: tiếng Việt ngắn, phổ thông (skill `tu-ngu-giao-dien`). Màn hình bắt đầu, gợi ý phím, nguồn dữ liệu. |
| D13 | Việc chạy lâu: ≤5 luồng, ưu tiên BELOW_NORMAL; ghi file nguyên tử + file `.done`; chạy lại cùng lệnh thì làm tiếp. Dữ liệu tải về cache ở `data/raw/` (không tải lại nếu đã có). |
| D14 | (2026-12-18) **Ánh sáng thật hơn** trên web: AO màn hình (GTAO/SSAO), chiếu sáng bằng HDRI bầu trời CC0, chỉnh màu kiểu máy ảnh, khử răng cưa; giữ fps: Thấp ≥ 45, Cao ≥ 30 trên iGPU máy này. |
| D15 | (2026-12-18) **Bộ chi tiết nhà ống + vết bẩn**: cửa cuốn, cửa sắt xếp, máy điều hòa, dây điện, biển hiệu chung chung (không tên thật), cây ban công, mái tôn, bồn nước; vệt ố/rỉ/rêu. Mọi nhà (không chỉ vùng chi tiết) có cửa sổ theo tầng trong texture. Mesh không va chạm đặt tên có `_NoCol`. |
| D16 | (2026-12-18) **Ảnh mặt tiền thật** cho dãy nhà quanh hồ từ **Mapillary** (CC BY-SA 4.0, ghi công trong game) — cần token miễn phí của anh. Không dùng Google Street View (điều khoản cấm). Panoramax đã kiểm: chỉ 29 ảnh, ban đêm → không dùng. |
| D17 | (2026-12-18) Lên **GitHub repo `dothai1990/phieu-du` (anh đổi sang CÔNG KHAI 2026-12-18) + Git LFS** (asset .glb/ảnh + cache `data/raw` để dựng lại offline). Có **bộ cài** `setup/install.py` (chơi / dựng lại: tải Blender portable + BlenderGIS ghim phiên bản, kiểm dữ liệu) + `INSTALL.md`. Không đưa: `data/work`, ảnh kiểm tra, `tools/`. Commit/push chỉ khi anh OK. |
| D18 | (2026-12-18) **Nhiều vùng**: giao diện KHÔNG mang tên Hồ Gươm; Hồ Gươm chỉ là 1 vùng dựng sẵn. Thế giới = vùng (region: gốc tọa độ + phép chiếu riêng, vd "ha-noi") gồm lưới ô (tile) 100 m; mở rộng sang phụ cận = thêm ô vào cùng vùng, ô cũ giữ nguyên (seed theo OSM id, dữ liệu gốc cache theo ô). Thành phố khác = vùng mới. Web tải ô theo khoảng cách. Làm sau vòng 2 (bộ nhà ống + ánh sáng làm mẫu cho thư viện phong cách). **Tên app: "Phiêu Du"** (anh chọn 2026-12-18); vùng hiện như "Hà Nội · Hồ Gươm". |
| D19 | (2026-12-18) **Chọn nhân vật** ở màn hình bắt đầu: **Chim Lạc (mặc định)**, Bồ câu, Hạc, Cò trắng. Chim Lạc = dáng chim thật (họ cò/hạc) mang nét trống đồng Đông Sơn (mỏ dài, mào, đuôi dài, hoa văn cánh), tự thiết kế. Mỗi con có kích thước, bán kính va chạm, khoảng camera, tốc độ/kiểu bay riêng (sẻ/bồ câu nhanh, len phố; hạc/cò to, lượn chậm). Hoạt ảnh chung tên: Idle, Walk, Flap, Glide, Land. Asset: web/assets/characters/<id>.glb + manifest `characters`. Làm sau đợt cỏ/cầu/cây. |
| D20 | (2026-12-18, thay D9) **Điều khiển kiểu "thú cưỡi bay"**: chuột (khóa con trỏ, không cần bấm) = **nhìn tự do quanh nhân vật, nhân vật vẫn bay thẳng theo hướng cũ**. W/S tiến/lùi theo hướng nhân vật; A/D rẽ (nghiêng cánh); Space lên/cất cánh; X hoặc Shift xuống; **giữ chuột phải = lái theo hướng camera** (hướng + độ ngóc/chúc); giữ cả hai chuột = bay tới; cuộn chuột = xa/gần; camera tự trôi về sau lưng khi bay mà không nhìn quanh (bật/tắt được). Đi bộ dùng cùng phím. Làm cùng đợt chọn nhân vật (D19). |
| D21 | (2026-12-18) **Bản điện thoại: chỉ Android** (không làm iPhone). Gồm: chế độ đồ họa "Điện thoại" (tắt AO/phản chiếu thật, giảm cỏ/khoảng nhìn/DPR, cây phẳng sớm), texture KTX2, tải theo ô (D18, bắt buộc), điều khiển cảm ứng (cần ảo trái, vuốt phải nhìn tự do, nút lên/xuống/lái theo camera, tùy chọn nghiêng máy), PWA rồi APK (dùng quy trình APK gọn nhẹ có sẵn trên máy, xem memory android-apk-lightweight-build). Mục tiêu ≥ 30 fps trên Android tầm trung khá (≈2022+). Thứ tự: sau D19/D20 và D18. Thử máy thật cần mở server ra mạng nội bộ — hỏi anh trước. |
| D22 | (2026-12-18) Thêm mức đồ họa **"Tối đa"** (Thấp / Cao / Tối đa) cho máy mạnh: ưu tiên chân thật, không ràng buộc fps của iGPU (máy này chỉ cần chạy được, không lỗi); mục tiêu tham khảo ≥ 60 fps 1440p trên GPU rời tầm RTX 3070 (chưa đo được). Gồm: AO đầy đủ nhiều mẫu, bóng đổ phân tầng độ phân giải cao, sương thể tích + tia nắng, phản chiếu hồ đầy đủ, cỏ/cây dày và xa hơn, LOD xa hơn, DPR gốc, texture/HDRI độ phân giải cao (file riêng *_hi, chỉ tải khi chọn Tối đa). Anh sẽ thử trên máy mạnh. |
| D23 | (2026-12-18) **Nhà vùng xa đa dạng**: chia lô nhà ống theo mặt tiền (đa giác cắt vuông góc mặt phố, tường chung với nhà cao hơn/bằng ẩn đi); 5 kiểu nhà theo vùng/phố/thẻ OSM (nhà ống phố cổ, nhà cũ, Pháp vàng ocher cửa chớp xanh mái ngói, hiện đại kính, tập thể); mỗi lô có tầng/cao tầng/màu/kiểu mái riêng (mái dốc thật gable/hip, mái bằng + phòng sân thượng + bồn nước, tôn, ngói, vườn); mặt tiền và mái vẽ bằng **shader thủ tục** (không texture) theo thuộc tính đỉnh. Ảnh thật tham chiếu: `data/raw/buildings/refs/`, nghiên cứu `docs/research/buildings.md`. Nhà vùng chi tiết (kit) và 175 nhà mặt hồ giữ nguyên. |
| D24 | (2026-12-18) **Cửa thật từ ảnh**: (1) bộ ảnh cửa sổ/cửa đi/mặt tiền cửa hàng/ban công cắt + nắn phẳng từ ảnh Wikimedia Commons phố Hà Nội (chỉ CC0/PD/CC BY/CC BY-SA; ghi tác giả trong "Nguồn dữ liệu"; atlas phái sinh theo CC BY-SA), shader chọn ảnh theo từng ô cửa; (2) cửa lõm thật (thành, bậu, kính lùi) cho nhà trong ~100 m quanh camera, dùng cùng atlas; (3) mép mềm theo khoảng cách + khung có độ dày + viền tối trong; (4) kính phản chiếu trời/nhà đối diện theo góc nhìn, rèm/đồ đạc mờ sau kính; (5) hậu kỳ kiểu máy ảnh: TAA ở Tối đa, hạt phim nhẹ, nhạt màu theo không khí ở xa. Không dùng Mapillary (anh chọn Wiki). |

## Hợp đồng giữa các phần (contract)

- **Hệ tọa độ**: mét, gốc = tâm hồ `21.0288 N, 105.8525 E`, chiếu cục bộ (ENU, hoặc UTM 48N rồi trừ gốc). Trong glTF/three.js: **+X = Đông, +Y = lên, −Z = Bắc**. Mặt đất ≈ y = 0, mặt nước hồ y = −0.6.
- **File asset** (`web/assets/`):
  - `city.glb` — nền, đường, vỉa hè, nước hồ (mesh tên `Water`), nhà (gộp theo ô lưới 100 m, tên `Bldg_<ô>`), cây (tên `TreeInstances_*` hoặc file `trees.json` vị trí để web tự instance).
  - `landmarks.glb` — mỗi công trình là 1 node gốc: `ThapRua`, `CauTheHuc`, `DenNgocSon`, `ThapBut`.
  - `pigeon.glb` — 1 skinned mesh, dài ~0.33 m, animation đúng tên ở D8.
  - `colliders.glb` (tùy chọn) — lưới đơn giản cho va chạm; nếu không có, web dùng chính mesh nhà (BVH).
  - Chiếu tọa độ: **chỉ dùng `pipeline/geo.py`** (`to_blender()` trong Blender; exporter glTF +Y-up tự đổi sang `to_scene()`).
  - Bồ câu: gốc tọa độ ở chân, **mặt hướng −Z** (local), đơn vị mét. Công trình biểu tượng: đặt sẵn ở tọa độ thế giới, web chỉ việc thêm vào cảnh.
  - `manifest.json` do pipeline thành phố ghi (gồm cả mục landmarks/pigeon nếu file tồn tại) — danh sách file, bbox, gốc tọa độ, nguồn dữ liệu + ghi công (attribution).
- **Ghi công bắt buộc**: © OpenStreetMap contributors (ODbL); Esri World Imagery (nếu dùng); Poly Haven / ambientCG (CC0, ghi để lịch sự).

## Ngoài phạm vi v1
Người đi đường, xe cộ, ngày/đêm động, điện thoại/cảm ứng, nhiều người chơi, Google 3D Tiles.
