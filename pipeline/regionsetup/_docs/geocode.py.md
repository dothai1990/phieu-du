# geocode.py

Cập nhật: 2026-12-23

**Mục đích**: D29 — sửa/đoán tên địa điểm gõ sai, trả danh sách ứng viên đã xếp hạng cho màn chọn.

**Vào/ra**: `resolve(text, country=None, limit=5)` → `{query, folded, country_hint, candidates[], ambiguous, ambiguous_reason, confidence, routes[]}`. Mỗi ứng viên: `name` (tên theo tiếng Việt nếu OSM có, `accept-language: vi,en`), `context` ("thành phố, tỉnh, nước"), `label` = `name — context` (dùng thẳng cho màn chọn), `name_en`, `lat/lon`, `bbox` (khung OSM của đối tượng), `osm`, `category/type`, `kind` (lake/landmark/temple/street/district/city/nature/other → cỡ khung ở propose), `country_code`, `importance`, `route` (bước nào tìm ra), `via` (chuỗi đã gửi), `score`, `match`. Hàm phụ: `fold`, `variants`, `nominatim`, `wiki_search`, `type_info`, `text_match`, `haversine_km`.

**Logic / vì sao**:
- Bước 1 (luôn chạy): Nominatim với chuỗi gốc + biến thể từ `variants()`: viết tắt (`tp`, `hn`, `hcm`, `q`, `p`…), biệt danh (`ALIASES`: ho guom, bo ho, lang bac, sai gon, sapa, dalat…), tên Hán-Việt → Anh (`TRANSLIT`: hang chau→hangzhou, "tay ho" → "west lake" chỉ khi cạnh thành phố Trung Quốc), sửa chính tả từ chung + tên lớn (`VOCAB`, difflib ≥ 0,8: lak→lake, towr→tower, crosing→crossing, inri→inari, barcelon→barcelona). Mỗi biến thể = 1 yêu cầu (cache).
- Bước 2 (khi điểm cao nhất < `GOOD_SCORE` 0,62): Wikipedia search `srinfo=suggestion` (vi + en; ja + zh khi có chữ CJK) → gợi ý + tiêu đề đầu → Nominatim. Vòng 2: cứu "nha tho lon ha noi" (→ St. Joseph's Cathedral) và "ho hoam kiem" (gợi ý "ho hoan kiem").
- Bước 3: bỏ dần từ cuối (còn ≥ 2 từ).
- Điểm = 0,40·khớp chữ với câu người gõ + 0,15·khớp với chuỗi đã gửi + 0,25·importance + 0,15·ưu tiên loại + thiên vị nước (+0,15 đúng nước gợi ý, −0,05 khác) − phạt bước (alias 0, spellfix 0,02, translit 0,03, wiki-suggest 0,05, wiki-title 0,10, trim 0,06/từ) − 0,05 nếu tên bắt đầu bằng "Phường/Quận/Xã/…" mà người gõ không gõ (để "Văn Miếu" thắng "Phường Văn Miếu") − 0,10 cho quán/cửa hàng/khách sạn trùng tên ("Phở Cồ" khi gõ "pho co").
- Khớp chữ: mỗi từ của câu tìm từ gần nhất ở tên/các tên khác/display_name (gộp âm tiết: "hanoi" = "ha noi"); từ khớp < 0,75 chỉ tính 20 %; trộn 30 % độ phủ tên chính (tốt nhất trong name/name:vi/name:en).
- Nước gợi ý: `--country` hoặc từ trong câu/biến thể (ha noi, kyoto, barcelona, hang chau… xem `COUNTRY_WORDS`) — chỉ để xếp hạng, không lọc.
- Gộp theo OSM id, rồi gộp trùng tên trong 1 km. Mơ hồ khi ứng viên 2 cách ứng viên 1 > 5 km và điểm kém ≤ 0,08, hoặc confidence < 0,45.

**Lưu ý**: bảng ALIASES/VOCAB/COUNTRY_WORDS cố ý nhỏ; đuôi dài để Wikipedia lo. Kết quả 30/30 top-1 là trên bộ thử mà bảng đã được chỉnh theo (có nguy cơ khớp quá), tên lạ ngoài bộ có thể cần chọn tay. Photon công khai 503 (vòng 2) — không dùng. Đổi trọng số → chạy lại tests (offline, tất định).

## Liên quan
`net.py` (cache, giãn cách), `propose.py` (dùng `fold`, `kind`, `bbox`), `docs/research/realdata_feasibility.md` R2.7

## Được dùng bởi
`cli.py`, `propose.py` (`fold`), `tests/test_resolver.py`
