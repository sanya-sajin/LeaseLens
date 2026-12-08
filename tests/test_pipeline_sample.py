"""End-to-end checks against the SAMPLE warehouse (run `make sample` first).

These catch regressions in the dbt models plus the Python search on top.
"""

from pathlib import Path

import pytest

from leaselens.address import parse_address
from leaselens.db import connect
from leaselens.search import find_candidates

DB = Path(__file__).resolve().parent.parent / "data_sample" / "warehouse.duckdb"
pytestmark = pytest.mark.skipif(not DB.exists(), reason="run `make sample` first")


@pytest.fixture(scope="module")
def con():
    c = connect(DB)
    yield c
    c.close()


def test_sql_address_cleanup(con):
    got = con.execute(
        "select norm_street('Parker Hill Av.'), norm_street('45 HEMENWAY STREET'), zip5('2115')"
    ).fetchone()
    assert got == ("PARKER HILL AVE", "45 HEMENWAY ST", "02115")


def test_owner_name_cleanup(con):
    a, b = con.execute(
        "select norm_owner('SUNRISE HOLDINGS L.L.C.'), norm_owner('Sunrise Holdings LLC')"
    ).fetchone()
    assert a == b == "SUNRISE HOLDINGS"


def test_search_finds_typed_address(con):
    addr = con.execute("select address from mart_lots where not is_condo limit 1").fetchone()[0]
    # type it sloppily: lower case, suffix spelled out
    sloppy = addr.lower().replace(" st", " street").replace(" ave", " avenue")
    cands = find_candidates(con, parse_address(sloppy))
    assert cands and cands[0].score >= 95


def test_search_tolerates_typos(con):
    cands = find_candidates(con, parse_address("26 Hemmenway St"))
    assert cands and "Hemenway" in cands[0].display_address


def test_planted_landlord_is_worst(con):
    worst = con.execute(
        "select network_name from mart_owner_networks "
        "where landlord_issue_percentile is not null order by landlord_issue_percentile desc limit 1"
    ).fetchone()[0]
    assert "SUNRISE" in worst
