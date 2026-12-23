"""Probe GlobalBuildingAtlas LoD1 (source.coop parquet, tile e105_n25_e110_n20) + Google 2.5D Temporal bucket listing."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import pyarrow.parquet as pq, pyarrow.fs as pafs
fs = pafs.S3FileSystem(anonymous=True, region="us-west-2")
p = "us-west-2.opendata.source.coop/tge-labs/globalbuildingatlas-lod1/e105_n25_e110_n20.parquet"
print(fs.get_file_info(p))
f = pq.ParquetFile(fs.open_input_file(p))
print(f.schema_arrow); print("row groups", f.metadata.num_row_groups, "rows", f.metadata.num_rows)
md = f.metadata
for i in range(min(3, md.num_row_groups)):
    rg = md.row_group(i)
    print(i, rg.num_rows, [(rg.column(j).path_in_schema, rg.column(j).statistics.min if rg.column(j).statistics else None, rg.column(j).statistics.max if rg.column(j).statistics else None) for j in range(rg.num_columns) if rg.column(j).path_in_schema.startswith("bbox") or "height" in rg.column(j).path_in_schema])
B = "https://storage.googleapis.com/storage/v1/b/open-buildings-temporal-data/o"
st, b = http(f"{B}?prefix=v1/&delimiter=/&maxResults=10", timeout=40)
print("GOOGLE temporal", st, b[:600])
