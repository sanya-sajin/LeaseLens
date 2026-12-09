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
    # a numbered building, picked in a fixed order so the test is deterministic
    addr = con.execute(
        "select address from mart_lots where not is_condo and regexp_matches(address, '^[0-9]') "
        "order by lot_id limit 1"
    ).fetchone()[0]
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


def test_side_lot_resolved_by_home_address(con):
    # Decision #10: the planted complaint sits on an address shared by a house
    # and an empty side lot. It should land on the house, and say how.
    lot_id, method = con.execute(
        "select lot_id, match_method from int_service_requests_matched where case_id = '101008888888'"
    ).fetchone()
    assert method == "home_address"
    assert lot_id != "0999999000"  # not the side lot
    building_type = con.execute("select building_type from mart_lots where lot_id = ?", [lot_id]).fetchone()[0]
    assert building_type is not None  # a ranked home, not land


def test_owner_display_rule(con):
    # Decision #11: companies, business trusts and institutions are named;
    # people and personal/family trusts are not.
    names = {
        "SUNRISE HOLDINGS LLC": True,
        "CALUMET STREET REALTY TRUST": True,
        "TRUSTEES OF BOSTON COLLEGE": True,
        "BOSTON HOUSING AUTHORITY": True,
        "OBRIEN KATHLEEN M": False,
        "ANN MARIE FOSS REVOCABLE TRUST": False,
        "MURRAY FAMILY REALTY TRUST": False,
        "ROBERT RUGO 1995 TRUST": False,
    }
    for name, shown in names.items():
        got = con.execute("select display_owner(?)", [name]).fetchone()[0]
        assert (got == name) is shown, name


def test_no_individual_named_in_app_tables(con):
    # The sample data's private owners must not appear in any table the app reads.
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "make_sample_data", Path(__file__).parent.parent / "scripts" / "make_sample_data.py")
    sample = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sample)
    shown = " ".join(str(r[0]) for r in con.execute("""
        select owner_name from mart_parcels union all select owner_name from mart_lots
        union all select network_name from mart_owner_networks
        union all select owner_names from mart_owner_networks
    """).fetchall())
    for person in sample.INDIVIDUALS:
        assert person not in shown, person
    assert "Individual owner" in shown
    assert "CALUMET STREET REALTY TRUST" in shown  # the planted landlord stays visible


def test_every_home_is_ranked_against_its_type(con):
    # Decision #12: buildings are ranked within their own type, so a home with
    # no unit count still gets a percentile.
    unranked = con.execute("""
        select count(*) from mart_lots
        where building_type is not null and peer_group_size >= 10 and issue_percentile is null
    """).fetchone()[0]
    assert unranked == 0
    types = {r[0] for r in con.execute("select distinct building_type from mart_lots").fetchall()}
    assert {"Three-family home", "Condo building"} <= types
