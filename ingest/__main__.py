"""Download Boston open data into data/raw as Parquet.

    python -m ingest                    # download everything (skips unchanged files)
    python -m ingest --only violations  # one source
    python -m ingest --list             # show which files would be picked, download nothing
    python -m ingest --check            # compare downloaded columns with config expectations
    python -m ingest --force            # re-download even if unchanged

Steps for each source:
  1. Ask the CKAN API which files ("resources") the dataset has.
  2. Pick files using the rules in config/sources.yml.
  3. Skip files whose last_modified matches what we downloaded before.
  4. Stream the CSV to disk, then convert it to Parquet with DuckDB.
     Every column is stored as text: types are decided later, in the dbt
     staging models, where bad values can be handled on purpose.
  5. Record what we did in data/raw/_manifest.json.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "sources.yml"
RAW = ROOT / "data" / "raw"
MANIFEST = RAW / "_manifest.json"
HEADERS = {"User-Agent": "leaselens/0.1 (personal open-data project)"}


# ---------------------------------------------------------------- discovery
def list_resources(portal: str, dataset: str) -> list[dict]:
    r = requests.get(f"{portal}/api/3/action/package_show", params={"id": dataset},
                     headers=HEADERS, timeout=60)
    r.raise_for_status()
    body = r.json()
    if not body.get("success"):
        raise RuntimeError(f"CKAN said no for {dataset}: {body.get('error')}")
    resources = body["result"]["resources"]
    for res in resources:
        res["name"] = resource_name(res)
    return resources


def resource_name(res: dict) -> str:
    # Some datasets (e.g. property-assessment) leave `name` empty and keep the
    # title in `name_translated` (CKAN's multilingual field), e.g. {"en": "Property Assessment FY2026"}.
    # Fall back to that, then to the file name from the URL, so every resource has a usable name.
    if res.get("name"):
        return res["name"]
    translated = res.get("name_translated") or {}
    if isinstance(translated, dict) and translated.get("en"):
        return translated["en"]
    return Path(res.get("url") or "").stem or res.get("id", "")


def pick_resources(resources: list[dict], rules: dict) -> list[dict]:
    fmt = (rules.get("format") or "").upper()
    name_re = re.compile(rules["name_regex"], re.I) if rules.get("name_regex") else None
    excl_re = re.compile(rules["exclude_regex"], re.I) if rules.get("exclude_regex") else None
    picked = []
    for res in resources:
        name = res.get("name") or ""
        if fmt and (res.get("format") or "").upper() != fmt:
            continue
        if excl_re and excl_re.search(name):
            continue
        year = None
        if name_re:
            m = name_re.search(name)
            if not m:
                continue
            year = int(m.group(1)) if m.groups() else None
        if rules.get("min_year") and (year is None or year < rules["min_year"]):
            continue
        picked.append({**res, "_year": year})
    picked.sort(key=lambda r: (r["_year"] or 0, r.get("last_modified") or ""), reverse=True)
    if rules.get("latest_n"):
        picked = picked[: rules["latest_n"]]
    return picked


# ---------------------------------------------------------------- download
def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:80]


def download_csv(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    with requests.get(url, headers=HEADERS, stream=True, timeout=300) as r:
        r.raise_for_status()
        total = 0
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
                total += len(chunk)
                print(f"\r    {total / 1e6:8.1f} MB", end="", flush=True)
    print()
    tmp.rename(dest)


def csv_to_parquet(csv_path: Path, parquet_path: Path) -> tuple[int, list[str]]:
    con = duckdb.connect()
    rel = con.sql(
        "select * from read_csv(?, all_varchar = true, header = true, normalize_names = true,"
        " ignore_errors = true, strict_mode = false)",
        params=[str(csv_path)],
    )
    cols = rel.columns
    rel.write_parquet(str(parquet_path), compression="zstd")
    n = con.execute("select count(*) from read_parquet(?)", [str(parquet_path)]).fetchall()[0][0]
    return n, cols


# ---------------------------------------------------------------- main
def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}


def run(only: str | None, list_only: bool, force: bool) -> None:
    cfg = yaml.safe_load(CONFIG.read_text())
    manifest = load_manifest()
    for name, src in cfg["sources"].items():
        if only and name != only:
            continue
        print(f"\n== {name}  ({src['dataset']})")
        resources = pick_resources(list_resources(cfg["portal"], src["dataset"]), src.get("pick", {}))
        resources += [{"name": Path(u).stem, "url": u, "last_modified": None, "id": slug(u)}
                      for u in src.get("extra_urls") or []]
        if not resources:
            print("   !! no files matched the pick rules. Run with --list and adjust config/sources.yml")
            continue
        for res in resources:
            print(f"   - {res['name']}  (modified {res.get('last_modified')})")
        if list_only:
            continue

        out_dir = RAW / name
        out_dir.mkdir(parents=True, exist_ok=True)
        for res in resources:
            key = f"{name}/{res['id']}"
            pq = out_dir / f"{slug(res['name'])}.parquet"
            prev = manifest.get(key, {})
            if (not force and pq.exists() and res.get("last_modified")
                    and prev.get("last_modified") == res.get("last_modified")):
                print(f"   = unchanged, skipping {pq.name}")
                continue
            csv = ROOT / "data" / "_downloads" / f"{slug(res['name'])}.csv"
            print(f"   ↓ {res['url']}")
            download_csv(res["url"], csv)
            rows, cols = csv_to_parquet(csv, pq)
            csv.unlink()  # parquet is ~5-10x smaller; no need to keep the CSV
            manifest[key] = {
                "name": res["name"], "url": res["url"], "last_modified": res.get("last_modified"),
                "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "rows": rows, "columns": cols, "file": str(pq.relative_to(ROOT)),
            }
            MANIFEST.write_text(json.dumps(manifest, indent=2))
            print(f"   ✓ {rows:,} rows, {len(cols)} columns -> {pq.relative_to(ROOT)}")


def check() -> int:
    """Compare the columns we downloaded with what the models expect."""
    cfg = yaml.safe_load(CONFIG.read_text())
    problems = 0
    con = duckdb.connect()
    for name, src in cfg["sources"].items():
        files = sorted((RAW / name).glob("*.parquet"))
        if not files:
            print(f"{name:18s} not downloaded yet")
            problems += 1  # a missing source must stop the nightly run, not slip through
            continue
        for f in files:
            cols = {r[0] for r in con.sql(f"describe select * from read_parquet('{f}')").fetchall()}
            missing = [c for c in src.get("expected_columns", []) if c not in cols]
            status = "OK" if not missing else f"MISSING {missing}"
            problems += bool(missing)
            print(f"{name:18s} {f.name:45s} {status}")
            if missing:
                print(f"{'':18s} available: {sorted(cols)}")
    return problems


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(1 if check() else 0)
    run(a.only, a.list, a.force)
