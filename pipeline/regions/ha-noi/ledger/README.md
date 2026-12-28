# ledger/ (ha-noi)

Sổ chủ sở hữu nhà OSM theo tile (D18 P3a): `<tx>_<tz>.json` = `{version, region, tile, osm, buildings:[id đã sắp]}`. Do `pipeline/tilebuild.step_prep` ghi (nguyên tử); id nhà thuộc tile chứa tâm đa giác, tile đầu tiên ghi thì giữ chủ. Kiểm: `python pipeline/seam_check.py --ledger-only`. Commit git cùng dữ liệu tile.

## Liên kết
pipeline/tilebuild.py, pipeline/seam_check.py, pipeline/README.md mục "D18 P3a"
