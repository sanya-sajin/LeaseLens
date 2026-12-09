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


def test_web_reader_reads_but_cannot_write():
    # The website's login (sql/web_reader.sql). CI creates it with a known
    # password; elsewhere this test is skipped.
    password = os.environ.get("WEB_READER_PASSWORD")
    if not password:
        pytest.skip("WEB_READER_PASSWORD not set")
    with psycopg.connect(URL, user="web_reader", password=password) as conn:
        cur = conn.cursor()
        cur.execute("select count(*) from lots")  # search_path finds schema app
        assert cur.fetchone()[0] > 0
        cur.execute("select count(*) from meta.load_runs")
        cur.execute("select similarity('HEMENWAY ST', 'HEMMENWAY ST')")  # pg_trgm reachable
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            cur.execute("delete from lots")
        conn.rollback()
        cur.execute("set default_transaction_read_only = off")  # even if it turns read-only off...
        conn.commit()  # (the setting applies from the next transaction)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute("delete from lots")  # ...it has no write privilege


TRICKY_STREETS = [
    "Hemenway Street", "hemenway st.", "COMMONWEALTH AVENUE", "Commonwealth Av",
    "E Broadway", "Broadway", "Mass. Ave", "Parker Hill Ave", "St. Botolph Street",
    "  Beacon   St  ", "Melnea Cass Boulevard", "Peterborough Streets", "", None,
    "Harbor Point Blv", "O'Connell Way", "Park", "1st Street", "Fid Kennedy Avenue Apt 3",
]


def test_postgres_norm_street_matches_duckdb(cur):
    # Decision #13: two engines run the same street rules; this keeps them identical.
    import duckdb
    from pathlib import Path
    duck = duckdb.connect(str(Path(__file__).parent.parent / "data_sample" / "app.duckdb"), read_only=True)
    for street in TRICKY_STREETS:
        want = duck.execute("select norm_street(?)", [street]).fetchall()[0][0]
        cur.execute("select app.norm_street(%s)", [street])
        assert cur.fetchone()[0] == want, street
