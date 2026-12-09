"""Build the public project page (GitHub Pages) from the latest pipeline run.

The page is static HTML (pages/index.html) that reads a small stats.json.
This script writes that JSON from the warehouse and dbt's run results, then
copies dbt's generated docs site next to it:

    _site/index.html        landing page (from pages/)
    _site/stats.json        numbers from tonight's build
    _site/dbt/index.html    dbt docs: every model, column, test and the lineage graph

Usage (after `make build`, and `dbt docs generate --static` for the docs):
    python scripts/build_site.py [--data-dir data] [--out _site]
"""

from __future__ import annotations

import argparse
import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent


def match_methods(con: duckdb.DuckDBPyConnection, table: str) -> dict[str, float]:
    """Share of records matched by each method (sam_id, street+zip, ...)."""
    rows = con.execute(f"""
        select match_method, count(*) * 1.0 / sum(count(*)) over () as share
        from {table} group by 1 order by 2 desc
    """).fetchall()
    return {m: round(s, 4) for m, s in rows}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--out", default="_site")
    args = ap.parse_args()

    out = ROOT / args.out
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(ROOT / "pages", out)

    con = duckdb.connect(str(ROOT / args.data_dir / "warehouse.duckdb"), read_only=True)
    one = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731

    sources = [
        {"source": s, "records": n, "matched_share": round(share, 4),
         "earliest": a.date().isoformat(), "latest": b.date().isoformat()}
        for s, n, share, a, b in con.execute(
            "select source, records, matched_share, earliest, latest from mart_data_freshness"
        ).fetchall()
    ]

    # `make build` saves dbt's results as build_results.json, because
    # `dbt docs generate` later overwrites run_results.json.
    run = json.loads((ROOT / "transform/target/build_results.json").read_text())
    kinds = Counter((r["unique_id"].split(".")[0], r["status"]) for r in run["results"])

    stats = {
        "built_at": datetime.now(timezone.utc).isoformat(timespec="minutes"),
        "sources": sources,
        "counts": {
            "parcels": one("select count(*) from mart_parcels"),
            "buildings": one("select count(*) from mart_lots"),
            "addresses": one("select count(*) from mart_address_search"),
            "events": one("select count(*) from mart_events"),
            # networks that tie together 2+ differently named owners (e.g. several LLCs)
            "multi_owner_networks": one("select count(*) from mart_owner_networks where n_owner_names > 1"),
            "parcels_in_multi_owner_networks": one(
                "select sum(n_parcels) from mart_owner_networks where n_owner_names > 1"),
        },
        "match_methods": {
            "violations": match_methods(con, "int_violations_matched"),
            "requests": match_methods(con, "int_service_requests_matched"),  # housing-only already
        },
        "checks": {
            "models": kinds[("model", "success")],
            "tests_passed": kinds[("test", "pass")],
            "tests_total": sum(n for (k, _), n in kinds.items() if k == "test"),
            "seconds": round(run["elapsed_time"]),
        },
    }
    (out / "stats.json").write_text(json.dumps(stats, indent=2))

    docs = ROOT / "transform/target/static_index.html"
    if docs.exists():
        (out / "dbt").mkdir()
        shutil.copy(docs, out / "dbt/index.html")
    print(f"Site written to {out} ({'with' if docs.exists() else 'without'} dbt docs)")


if __name__ == "__main__":
    main()
