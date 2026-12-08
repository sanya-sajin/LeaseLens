"""Find and open the DuckDB database the app reads from."""

from __future__ import annotations

import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent

# First one that exists wins. app.duckdb is the slim export (marts only);
# warehouse.duckdb is the full dbt output.
CANDIDATES = [
    ROOT / "data" / "app.duckdb",
    ROOT / "data" / "warehouse.duckdb",
    ROOT / "data_sample" / "app.duckdb",
    ROOT / "data_sample" / "warehouse.duckdb",
]


def db_path() -> Path:
    if os.environ.get("LEASELENS_DB"):
        return Path(os.environ["LEASELENS_DB"])
    for p in CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError(
        "No database found. Run `make sample` (fake data) or `make all` (real data) first."
    )


def is_sample(path: Path) -> bool:
    return "data_sample" in path.parts


def connect(path: Path | None = None) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(path or db_path()), read_only=True)
