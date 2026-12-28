# test_resolver.py

Cập nhật: 2026-12-23

**Mục đích**: đo và giữ chất lượng resolver D29; tất định nhờ cassette.

**Vào/ra**: `python -m unittest pipeline.regionsetup.tests.test_resolver` (offline, 5 test). `python -m pipeline.regionsetup.tests.test_resolver [--record]`: in bảng từng truy vấn (rank, confidence, cờ AMBIG, nhãn top-1, bước) + TOP1/TOP5; `--record` gọi mạng cho phần thiếu và ghi cassette đề xuất (Overpass) cho ho guom, tay ho hang chau, kyoto fushimi inari, wat arun bangkok, notre dame paris.

**Logic / vì sao**: đúng = ứng viên trong bán kính `km` quanh điểm mong đợi (tên đổi theo ngôn ngữ, điểm thì không). Ngưỡng: top-5 ≥ n−1, top-1 ≥ n−4 (để chỗ cho đổi trọng số nhỏ). Kết quả 2026-12-23: **TOP1 30/30, TOP5 30/30** (18 vòng 2: trước đây Nominatim thuần 11/18 top-1).

**Lưu ý**: bảng ALIASES/VOCAB của geocode được chỉnh trên chính bộ này → số đẹp hơn thực tế với tên lạ. Thêm ca mới khó (không nằm trong bảng) để đo trung thực.

## Liên quan
`../../geocode.py`, `../../propose.py`, `../../net.py`, `experiments/realdata/s17_geocode.py` (18 truy vấn gốc)

## Được dùng bởi
CI / người chạy tay

- 2026-12-23: tự đặt stdout UTF-8 để chạy được trên console Windows mặc định (không cần PYTHONUTF8).
