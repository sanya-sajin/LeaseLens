"""Copy the app tables (mart_*) from DuckDB into Postgres, the website's serving database.

Why a second database? DuckDB is great for building the data (big scans,
one writer). A website needs the opposite: many small, concurrent reads
("give me this one building"). Postgres is built for that, so the pipeline
builds in DuckDB and publishes the finished tables to Postgres.

How a load works (a "blue/green" swap):
  1. Build every table in a side schema, `app_next`, while the site keeps
     reading the live schema, `app`.
  2. Check it: row counts match DuckDB, keys are unique, nothing is empty.
  3. In ONE transaction, rename `app` -> `app_old` and `app_next` -> `app`.
     Readers see either the old data or the new data, never half of each.
  4. Record the run in `meta.load_runs` (kept across loads).
  5. (Also published: app.norm_street(), the street cleanup function, so the
     website cleans typed addresses exactly like the pipeline did.)
  6. Re-grant read access to the website's login (`web_reader`, see
     sql/web_reader.sql): the new `app` schema starts with no grants.

Usage:
    python scripts/load_serving_db.py                     # data/app.duckdb -> $DATABASE_URL
    python scripts/load_serving_db.py --data-dir data_sample --min-lots 1

The connection string comes from the DATABASE_URL environment variable, or a
local `.env` file (never committed). In GitHub Actions it comes from a secret.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import duckdb
import psycopg
import yaml

ROOT = Path(__file__).resolve().parent.parent

# Which DuckDB tables to publish, under what name, and their keys/indexes.
# Indexes are what make "look up one building" fast: without one, Postgres
# would scan every row.
TABLES = {
    "mart_lots": {
        "name": "lots",
        "primary_key": ["lot_id"],
        "indexes": [["network_id"]],
    },
    "mart_parcels": {
        "name": "parcels",
        "primary_key": ["pid"],
        "indexes": [["lot_id"], ["network_id"]],
    },
    "mart_events": {
        "name": "events",
        "primary_key": [],
        "indexes": [["lot_id", "event_at"]],
    },
    "mart_owner_networks": {
        "name": "owner_networks",
        "primary_key": ["network_id"],
        "indexes": [],
    },
    "mart_address_search": {
        "name": "address_search",
        "primary_key": [],
        "indexes": [["street_number", "street_norm"], ["lot_id"]],
        # Trigram index: lets Postgres find "close" spellings fast, so a typo
        # like "Hemmenway" still finds "HEMENWAY ST". (pg_trgm splits text into
        # 3-letter chunks and compares how many chunks two strings share.)
        "trigram": ["street_norm"],
    },
    "mart_data_freshness": {
        "name": "data_freshness",
        "primary_key": ["source"],
        "indexes": [],
    },
}

# DuckDB type -> Postgres type. HUGEINT (128-bit) has no Postgres twin; our
# values are small counts, so they're cast to bigint on the way out.
TYPE_MAP = {
    "VARCHAR": "text",
    "BIGINT": "bigint",
    "HUGEINT": "bigint",
    "INTEGER": "integer",
    "DOUBLE": "double precision",
    "BOOLEAN": "boolean",
    "TIMESTAMP": "timestamp",
    "DATE": "date",
}


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    env_file = ROOT / ".env"
    if not url and env_file.exists():
        for line in env_file.read_text().splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "DATABASE_URL":
                url = value.strip().strip('"').strip("'")
    if not url:
        raise SystemExit("Set DATABASE_URL (environment variable or .env file). See .env.example.")
    return encode_password(url)


def encode_password(url: str) -> str:
    """Percent-encode the password so characters like @ # / : don't break the URL.

    postgresql://user:p@ss#1@host:5432/db  ->  postgresql://user:p%40ss%231@host:5432/db
    The host is everything after the LAST "@", so a password may contain "@".
    Already-encoded passwords (containing %XX) are left alone.
    """
    scheme, sep, rest = url.partition("://")
    userinfo, at, hostpart = rest.rpartition("@")
    if not sep or not at or ":" not in userinfo:
        return url
    user, _, password = userinfo.partition(":")
    if re.search(r"%[0-9A-Fa-f]{2}", password):
        return url
    return f"{scheme}://{user}:{quote(password, safe='')}@{hostpart}"


def git_sha() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def create_table(cur: psycopg.Cursor, duck: duckdb.DuckDBPyConnection, source: str, spec: dict) -> list[str]:
    """Create app_next.<name> with columns mirroring the DuckDB table. Returns the column names."""
    columns = duck.execute(f"describe {source}").fetchall()  # (name, type, ...)
    defs = []
    for name, dtype, *_ in columns:
        pg_type = TYPE_MAP.get(dtype)
        if pg_type is None:
            raise SystemExit(f"{source}.{name}: no Postgres type for DuckDB type {dtype}")
        defs.append(f'"{name}" {pg_type}')
    if spec["primary_key"]:
        defs.append(f'primary key ({", ".join(spec["primary_key"])})')
    cur.execute(f'create table app_next.{spec["name"]} ({", ".join(defs)})')
    return [c[0] for c in columns]


def copy_rows(cur: psycopg.Cursor, duck: duckdb.DuckDBPyConnection, source: str, spec: dict,
              cols: list[str], workdir: Path) -> int:
    """Stream one table: DuckDB writes a CSV, Postgres COPY reads it (much faster than INSERTs)."""
    types = {name: dtype for name, dtype, *_ in duck.execute(f"describe {source}").fetchall()}
    select_list = ", ".join(f'"{c}"::bigint as "{c}"' if types[c] == "HUGEINT" else f'"{c}"' for c in cols)
    csv = workdir / f"{spec['name']}.csv"
    # \N marks NULL in both tools, so empty strings stay empty strings.
    duck.execute(f"copy (select {select_list} from {source}) to '{csv}' (header, nullstr '\\N')")
    col_list = ", ".join(f'"{c}"' for c in cols)
    with cur.copy(f"copy app_next.{spec['name']} ({col_list}) from stdin "
                  f"with (format csv, header true, null '\\N')") as copy:
        with csv.open("rb") as f:
            while chunk := f.read(1 << 20):
                copy.write(chunk)
    return cur.execute(f"select count(*) from app_next.{spec['name']}").fetchone()[0]


def norm_street_sql(schema: str) -> str:
    """Postgres version of the pipeline's norm_street() macro (decision #13).

    Generated from the SAME street-suffix list in dbt_project.yml, so the
    website cleans a typed street exactly like the pipeline cleaned the city's
    records. tests/test_serving_db.py checks both engines agree.
    """
    suffixes = yaml.safe_load((ROOT / "transform" / "dbt_project.yml").read_text())["vars"]["street_suffixes"]
    for word in [*suffixes, *suffixes.values()]:
        assert re.fullmatch(r"[A-Z]+", word), word  # safe to inline into SQL
    whens = "\n".join(
        f"        when '{variant}' then regexp_replace(t, ' [A-Z]+$', ' {canonical}')"
        for variant, canonical in suffixes.items())
    return f"""
create function {schema}.norm_street(s text) returns text
language sql immutable parallel safe as $$
    select case substring(t from ' ([A-Z]+)$')
{whens}
        else t end
    from (select nullif(trim(regexp_replace(regexp_replace(
              upper(coalesce(s, '')), '[^A-Z0-9 ]', ' ', 'g'), '\\s+', ' ', 'g')), '') as t) cleaned
$$"""


def create_indexes(cur: psycopg.Cursor, spec: dict) -> None:
    table = spec["name"]
    for i, cols in enumerate(spec.get("indexes", [])):
        cur.execute(f'create index {table}_idx{i} on app_next.{table} ({", ".join(cols)})')
    for col in spec.get("trigram", []):
        cur.execute(f"create index {table}_{col}_trgm on app_next.{table} using gin ({col} gin_trgm_ops)")
    cur.execute(f"analyze app_next.{table}")  # refresh the planner's statistics


READER_ROLE = "web_reader"  # the website's read-only login (sql/web_reader.sql)


def grant_readers(cur: psycopg.Cursor) -> None:
    """Give the website's login read access to the freshly swapped-in schema.

    Grants belong to objects, and every load creates brand-new tables, so the
    grants have to be repeated each time. Skipped if the role doesn't exist yet.
    """
    cur.execute("select 1 from pg_roles where rolname = %s", [READER_ROLE])
    if not cur.fetchone():
        print(f"  (role {READER_ROLE} not found: skipping grants)")
        return
    cur.execute(f"grant usage on schema app, meta to {READER_ROLE}")
    cur.execute(f"grant select on all tables in schema app to {READER_ROLE}")
    cur.execute(f"grant select on meta.load_runs to {READER_ROLE}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--min-lots", type=int, default=50_000,
                    help="refuse to publish if fewer buildings than this (guards against an empty or broken build)")
    args = ap.parse_args()

    started = time.monotonic()
    db_file = ROOT / args.data_dir / "app.duckdb"
    duck = duckdb.connect(str(db_file), read_only=True)

    counts: dict[str, int] = {}
    try:
        conn = psycopg.connect(database_url())
    except psycopg.OperationalError as e:
        # Don't print the driver's message: it can echo parts of the connection
        # string (including the password) into public CI logs.
        raise SystemExit(f"Could not connect to the database ({type(e).__name__}). "
                         "Check DATABASE_URL: use the Supabase *Session pooler* string.") from None
    with conn, tempfile.TemporaryDirectory() as tmp:
        cur = conn.cursor()
        cur.execute("create extension if not exists pg_trgm")
        cur.execute("drop schema if exists app_next cascade")
        cur.execute("create schema app_next")

        for source, spec in TABLES.items():
            cols = create_table(cur, duck, source, spec)
            n = copy_rows(cur, duck, source, spec, cols, Path(tmp))
            expected = duck.execute(f"select count(*) from {source}").fetchone()[0]
            if n != expected:
                raise SystemExit(f"{spec['name']}: loaded {n:,} rows but DuckDB has {expected:,}. Not publishing.")
            create_indexes(cur, spec)
            counts[spec["name"]] = n
            print(f"  {spec['name']:16s} {n:>9,} rows")

        cur.execute(norm_street_sql("app_next"))  # moves with the schema in the swap

        if counts["lots"] < args.min_lots:
            raise SystemExit(f"Only {counts['lots']:,} buildings (minimum {args.min_lots:,}). Not publishing.")

        # The swap: everything above happened inside one transaction, which
        # psycopg commits when the `with` block ends. Until then, readers keep
        # seeing the old `app` schema.
        cur.execute("drop schema if exists app_old cascade")
        cur.execute("select 1 from information_schema.schemata where schema_name = 'app'")
        if cur.fetchone():
            cur.execute("alter schema app rename to app_old")
        cur.execute("alter schema app_next rename to app")
        cur.execute("drop schema if exists app_old cascade")

        cur.execute("""
            create schema if not exists meta;
            create table if not exists meta.load_runs (
                loaded_at   timestamptz primary key,
                git_sha     text,
                data_dir    text,
                row_counts  jsonb,
                seconds     double precision
            )""")
        cur.execute(
            "insert into meta.load_runs values (%s, %s, %s, %s, %s)",
            [datetime.now(timezone.utc), git_sha(), args.data_dir, json.dumps(counts),
             round(time.monotonic() - started, 1)],
        )
        # Same transaction as the swap: the site never sees the new schema without access.
        grant_readers(cur)

    print(f"Published {sum(counts.values()):,} rows to schema `app` in {time.monotonic() - started:.0f} s")


if __name__ == "__main__":
    main()
