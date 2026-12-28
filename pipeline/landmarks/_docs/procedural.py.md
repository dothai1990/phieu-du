# procedural.py

Cập nhật: 2026-12-24 (vòng sửa 2)

Tầng "công trình tự động" cho MỌI vùng: dựng từ `data/raw/landmarks/<vùng>/footprints.json` + `inventory.json` (`inventory.py`) + `wikidata_era.json` (`fetch_wikidata.py`, năm xây P571). Dựng mọi ưu tiên 1–3 trừ nhà đã có mô hình tay (`iconic.NODES`).

## Bản đồ
- `HINTS`: gợi ý tay theo node (họ kiến trúc, màu, năm, kiểu tháp kính). Ghi từ trí nhớ, chưa so ảnh → coi là `verify`.
- `PAL` / `GLASS` / `pal(M, key)`: bảng màu Hà Nội (vàng Đông Dương, kem, be, xám sơn, bê tông, đá granite, ngói đỏ, ngói rêu, kính xanh/lục/bạc, nhôm); vật liệu tạo khi dùng lần đầu.
- `family_of`: HINTS > thẻ thờ tự (church/temple) > tượng đài > ≥12 tầng hoặc ≥40 m = `tower` > năm (start_date / Wikidata: <1945 `colonial`, 1920–45 bảo tàng/thư viện/trường = `indochine`, <1992 `socialist`, sau đó `modern`/`neo`) > `why` có heritage > chức năng > số tầng. Phần `building:part` cao ≥40 m ép `tower`, ≥22 m đổi colonial → `neo`.
- Mặt tiền `facade(k, ring, z0, floors, S)` + `place()`: cửa theo từng ô, KHÔNG lưới đều: ô góc là trụ (cửa hẹp), ô giữa to hơn/vòm, ban công tầng 2, mày cửa; kiểu ô: `arcade`, `arch`, `tall`, `tall_bal`, `small`, `shop`, `sq` (xã hội chủ nghĩa: mẫu `WLW`/`LWWL`… = cửa sổ / lô gia lõm, mặt dài nhất có lam bê tông), `ribbon`, `pair`, `veranda`.
- Họ: `colonial` (gờ tầng, trụ áp, khối giữa nhô + trán tam giác, cột nếu nhà hát/ngân hàng/toà án, mái ngói đỏ hoặc mansard đá đen), `indochine` (hiên vòm, mái ngói 2 tầng mái hiên sâu), `socialist` (gờ sàn dày, lô gia, lam, mái bằng + tum thang), `modern` (kính băng + nẹp nhôm hoặc cửa đôi, khối kỹ thuật), `neo` (colonial nhiều tầng, ban công, có thể vòm), `tower` (chân đế granite, tường kính + đố + băng, kiểu `frame`/`bands`/`punch`, đỉnh lùi + vây + cột ăng-ten), `temple` (tường vàng thấp, mặt đỏ son, trụ xám, mái cong đầu đao `B.roof`, 2 tầng mái nếu lớn), `church` (cửa nhọn, mái hồi, tháp chuông + chóp), `monument`.
- Mái: `hip` (mái 4 dốc bất kỳ chân nhà, dùng `geom2d.safe_inset`, cao bị kẹp theo bề rộng), `gable` (hồi thật theo hộp định hướng), `mansard` (+ cửa mái), `parapet`; `roof_part` cho từng `building:part`.
- Ngân sách tam giác `BUDGET = 8000`/nhà: `fit_bay` nới khoảng cách ô cửa khi ước lượng vượt. Biến thể trong họ = crc32(tên node) → cố định.
- Lỗi cũ "mái đỏ lật ngược khổng lồ" (node `LM`, `roof:shape=gabled`, chân nhà cong lõm): `offset(-0.49·w)` lật ra ngoài → nay `safe_inset` + kẹp chiều cao.
- Một chân nhà lỗi thì in traceback + `PROC fail` rồi bỏ qua; mỗi nhà in `PROC <node> <họ>`.

## Liên quan
- `iconic.py` (K, window, pavilion, columns, dome), `geom2d.py`, `bl_common.py`, `inventory.py`, `fetch_wikidata.py`.

## Được dùng bởi
- `build_landmarks.py` (env `LANDMARKS_PROC=0` tắt, `LANDMARKS_REGION` chọn vùng), `build_iconic.py --proc`.
