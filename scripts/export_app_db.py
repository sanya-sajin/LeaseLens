"""Copy only what the app needs (mart_* tables + SQL functions) into a small file.

The full warehouse holds every 311 request and violation since 2011 and
views that point at local Parquet files. The app only needs the marts, so the
deployed version stays small enough to ship to Streamlit Cloud.

    python scripts/export_app_db.py                 # data/warehouse.duckdb -> data/app.duckdb
    python scripts/export_app_db.py --data-dir data_sample
"""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

ap = argparse.ArgumentParser()
ap.add_argument("--data-dir", default="data")
d = Path(ap.parse_args().data_dir)
src, dst = d / "warehouse.duckdb", d / "app.duckdb"
dst.unlink(missing_ok=True)

con = duckdb.connect()
con.execute(f"attach '{src}' as w (read_only)")
con.execute(f"attach '{dst}' as a")
con.execute("copy from database w to a (schema)")  # table shells + macros, no data
objects = con.execute(
    "select table_name, table_type from information_schema.tables where table_catalog = 'a'"
).fetchall()
for name, kind in objects:
    if not name.startswith("mart_"):
        con.execute(f"drop {'view' if kind == 'VIEW' else 'table'} a.main.{name}")
    else:
        con.execute(f"insert into a.main.{name} select * from w.main.{name}")
con.execute("detach a")
print(f"{dst}: {dst.stat().st_size / 1e6:.1f} MB")
