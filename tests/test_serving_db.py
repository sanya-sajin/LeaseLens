"""Checks on the Postgres serving database after `load_serving_db.py`.

Skipped unless DATABASE_URL is set. CI starts a throwaway Postgres, loads the
SAMPLE data into it, and runs these.
"""

import os

import pytest

psycopg = pytest.importorskip("psycopg")
URL = os.environ.get("DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="DATABASE_URL not set")


@pytest.fixture(scope="module")
def cur():
    with psycopg.connect(URL) as conn:
        yield conn.cursor()


def test_all_tables_published(cur):
    cur.execute("select table_name from information_schema.tables where table_schema = 'app' order by 1")
    assert [r[0] for r in cur.fetchall()] == [
        "address_search", "data_freshness", "events", "lots", "owner_networks", "parcels",
    ]


def test_load_run_recorded(cur):
    cur.execute("select row_counts from meta.load_runs order by loaded_at desc limit 1")
    counts = cur.fetchone()[0]
    assert counts["lots"] > 0 and counts["events"] > 0


def test_trigram_search_tolerates_typos(cur):
    # The website will search like this: same house number, closest street spelling.
    cur.execute("""
        select street_norm, similarity(street_norm, 'HEMMENWAY ST') as score
        from app.address_search
        where street_norm % 'HEMMENWAY ST'
        order by score desc limit 1
    """)
    row = cur.fetchone()
    assert row and row[0] == "HEMENWAY ST"


def test_building_lookup_uses_index(cur):
    cur.execute("select lot_id from app.lots limit 1")
    lot_id = cur.fetchone()[0]
    # Tiny sample tables are cheaper to scan than to index, so tell the planner
    # to avoid scans; this checks the index exists and is usable.
    cur.execute("set enable_seqscan = off")
    cur.execute("explain select * from app.lots where lot_id = %s", [lot_id])
    plan = " ".join(r[0] for r in cur.fetchall())
    assert "Index" in plan
