# treegen_fetch.py

Cập nhật: 2026-12-19

**Mục đích**: tải ambientCG Bark001..012 (CC0, 1K JPG Color + NormalGL) vào data/raw/trees/bark/<id>/. Có cache (.done).

## Được dùng bởi
treegen.py (prep_bark).

## 2026-12-24
- `--leaves`: tải LeafSet001..030 (2K JPG Color + Opacity + NormalGL, CC0) vào data/raw/trees/leaves/<id>/{diff,opa,nor}.jpg (28 bộ có; 029/030 không có bản JPG 2K). Ghi nguyên tử, nghỉ 1 s giữa các lần tải, User-Agent chung. Log: data/raw/trees/leaves_fetch.log.
