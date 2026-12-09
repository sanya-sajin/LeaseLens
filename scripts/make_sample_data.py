"""Generate a small, FAKE dataset shaped like Boston's open data.

Why this exists:
  * The pipeline and app can run end to end without downloading ~1 GB of city data.
  * CI (GitHub Actions) builds and tests every model against it on each push.
  * It contains a planted "landlord network" (several LLCs sharing one mailing
    address) so we can check that owner matching finds it.

Column names mirror the real Analyze Boston files as best we know them.
If the real files differ, fix the staging models, not this script, first.

Usage:
    python scripts/make_sample_data.py            # writes to ./data_sample/raw
    python scripts/make_sample_data.py --out DIR
"""

from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

SEED = 7

STREETS = [
    ("HEMENWAY ST", "02115", "Fenway"),
    ("PETERBOROUGH ST", "02215", "Fenway"),
    ("CALUMET ST", "02120", "Mission Hill"),
    ("PARKER HILL AVE", "02120", "Mission Hill"),
    ("COMMONWEALTH AVE", "02135", "Allston"),
    ("GORDON ST", "02134", "Allston"),
    ("CHISWICK RD", "02135", "Brighton"),
    ("DORCHESTER AVE", "02127", "South Boston"),
    ("E BROADWAY", "02127", "South Boston"),
    ("CENTRE ST", "02130", "Jamaica Plain"),
    ("SAVIN HILL AVE", "02125", "Dorchester"),
    ("WASHINGTON ST", "02121", "Dorchester"),
]

# A planted landlord network: different LLC names, one shared mailing address.
NETWORK_OWNERS = [
    "SUNRISE 41 HEMENWAY LLC",
    "SUNRISE HOLDINGS LLC",
    "CALUMET STREET REALTY TRUST",
    "PKR HILL PROPERTIES LLC",
    "SUNRISE HOLDINGS L.L.C.",
]
NETWORK_MAIL = ("PO BOX 5521", "NEWTON", "MA", "02459")

# A second, well-run small landlord to contrast with.
GOOD_OWNER = ("GREENLEAF HOMES LLC", ("12 ELM ST", "BROOKLINE", "MA", "02446"))

INDIVIDUALS = [
    "NGUYEN THANH", "OBRIEN KATHLEEN M", "SILVA JOAO", "PATEL RAJ", "COHEN DANA",
    "MURPHY SEAN", "GARCIA MARIA", "CHEN WEI", "SULLIVAN MARK", "WILLIAMS ANGELA",
]

VIOLATION_TYPES = [
    ("105 CMR 410.201", "Heating Facilities Required"),
    ("105 CMR 410.550", "Extermination of Insects, Rodents and Skunks"),
    ("105 CMR 410.500", "Owner's Responsibility to Maintain Structural Elements"),
    ("105 CMR 410.330", "Smoke Detectors and Carbon Monoxide Alarms"),
    ("780 CMR 1001", "Means of Egress"),
    ("105 CMR 410.351", "Owner's Installation and Maintenance Responsibilities"),
    ("9-1.3", "Unsafe and Dangerous"),
    ("780 CMR 105.1", "Failure to Obtain Permit"),
    ("105 CMR 410.750", "Mold / Dampness"),
]

SR_TYPES = [
    ("Housing", "Heat - Excessive  Insufficient", "Heat complaint"),
    ("Housing", "Unsatisfactory Living Conditions", "Unsatisfactory living conditions"),
    ("Housing", "Pest Infestation - Residential", "Pest infestation"),
    ("Environmental Services", "Rodent Activity", "Rodent activity"),
    ("Housing", "Mice Infestation - Residential", "Mice infestation"),
    ("Sanitation", "Improper Storage of Trash (Barrels)", "Trash storage"),
    ("Housing", "Poor Conditions of Property", "Poor conditions"),
    ("Street Lights", "Street Light Outages", "Street light out"),  # not housing; should be filtered out
    ("Highway Maintenance", "Request for Pothole Repair", "Pothole"),  # not housing
]


def rand_date(rng: random.Random, start: datetime, end: datetime) -> datetime:
    return start + timedelta(seconds=rng.randint(0, int((end - start).total_seconds())))


def winter_date(rng: random.Random, year: int) -> datetime:
    month = rng.choice([12, 1, 2])
    y = year if month == 12 else year + 1
    return datetime(y, month, rng.randint(1, 28), rng.randint(6, 23))


def build(out: Path) -> None:
    rng = random.Random(SEED)
    now = datetime(2026, 11, 30)

    assessment, sam, violations, requests = [], [], [], []
    pid_counter = 100000
    sam_counter = 1

    def next_pid() -> str:
        nonlocal pid_counter
        pid_counter += 1
        return f"0{pid_counter:05d}000"  # 10-digit, zero-padded like Boston PIDs

    lots = []  # (gis_id, st_num, street, zip, hood, owner, mail, res_units, is_condo, quality)
    for street, zipc, hood in STREETS:
        for _ in range(14):
            st_num = str(rng.randint(2, 400))
            gis_id = next_pid()
            roll = rng.random()
            if roll < 0.25:
                owner, mail, quality = rng.choice(NETWORK_OWNERS), NETWORK_MAIL, "bad"
            elif roll < 0.33:
                owner, mail, quality = GOOD_OWNER[0], GOOD_OWNER[1], "good"
            elif roll < 0.45:
                owner, mail, quality = None, None, "condo"
            else:
                owner = rng.choice(INDIVIDUALS)
                mail = (f"{st_num} {street}", "BOSTON", "MA", zipc)  # owner-occupant
                quality = "normal"
            res_units = rng.choice([1, 2, 3, 3, 3, 6]) if quality != "condo" else rng.choice([4, 6, 9])
            lots.append((gis_id, st_num, street, zipc, hood, owner, mail, res_units, quality))

    for gis_id, st_num, street, zipc, hood, owner, mail, res_units, quality in lots:
        yr_built = rng.choice([1890, 1900, 1905, 1910, 1920, 1925, 1960, 1985, 2015])
        base = dict(
            gis_id=gis_id, st_num=st_num, st_num2="", st_name=street, city="BOSTON",
            zip_code=zipc.lstrip("0"),  # real files sometimes drop the leading zero
            yr_built=str(yr_built), yr_remodel="", num_bldgs="1",
        )
        if quality == "condo":
            # condo main row + one row per unit, each unit its own parcel and owner
            assessment.append({**base, "pid": gis_id, "cm_id": "", "unit_num": "", "lu": "CM",
                               "lu_desc": "CONDO MAIN", "_owner": f"{st_num} {street} CONDOMINIUM TRUST",
                               "mail_addressee": "", "mail_street_address": f"{st_num} {street}",
                               "mail_city": "BOSTON", "mail_state": "MA", "mail_zip_code": zipc,
                               "own_occ": "N", "res_units": str(res_units), "total_value": "0"})
            for u in range(1, res_units + 1):
                unit_owner = rng.choice(INDIVIDUALS)
                owner_occ = rng.random() < 0.5
                assessment.append({**base, "pid": next_pid(), "cm_id": gis_id, "unit_num": str(u),
                                   "lu": "CD", "lu_desc": "RESIDENTIAL CONDO UNIT", "_owner": unit_owner,
                                   "mail_addressee": "",
                                   "mail_street_address": f"{st_num} {street} UNIT {u}" if owner_occ else "88 WALNUT ST",
                                   "mail_city": "BOSTON" if owner_occ else "NEWTON", "mail_state": "MA",
                                   "mail_zip_code": zipc if owner_occ else "02460",
                                   "own_occ": "Y" if owner_occ else "N", "res_units": "1",
                                   "total_value": str(rng.randint(450, 900) * 1000)})
                sam.append(dict(sam_address_id=str(sam_counter), full_address=f"{st_num} {street.title()} #{u}",
                                street_number=st_num, full_street_name=street.title(), unit=str(u),
                                zip_code=zipc, mailing_neighborhood=hood, building_id=gis_id, parcel_id=gis_id))
                sam_counter += 1
        else:
            # Real FY2026 files give the building type only as a land-use code and
            # leave res_units blank outside condo buildings, so the sample does too.
            lu, lu_desc = {1: ("R1", "SINGLE FAM DWELLING"), 2: ("R2", "TWO-FAM DWELLING"),
                           3: ("R3", "THREE-FAM DWELLING")}.get(res_units, ("R4", "APT 4-6 UNITS"))
            assessment.append({**base, "pid": gis_id, "cm_id": "", "unit_num": "", "lu": lu,
                               "lu_desc": lu_desc, "_owner": owner,
                               "mail_addressee": "C/O SUNRISE MGMT" if quality == "bad" else "",
                               "mail_street_address": mail[0], "mail_city": mail[1], "mail_state": mail[2],
                               "mail_zip_code": mail[3], "own_occ": "Y" if quality == "normal" else "N",
                               "res_units": "", "total_value": str(rng.randint(700, 2200) * 1000)})
        sam.append(dict(sam_address_id=str(sam_counter), full_address=f"{st_num} {street.title()}",
                        street_number=st_num, full_street_name=street.title(), unit="",
                        zip_code=zipc, mailing_neighborhood=hood, building_id=gis_id, parcel_id=gis_id))
        sam_counter += 1

        # --- violations: bad landlords get many, good ones few
        n_viol = {"bad": rng.randint(4, 14), "normal": rng.randint(0, 3), "good": rng.randint(0, 1),
                  "condo": rng.randint(0, 3)}[quality]
        for _ in range(n_viol):
            code, desc = rng.choice(VIOLATION_TYPES)
            dt = rand_date(rng, datetime(2019, 1, 1), now)
            is_open = rng.random() < (0.45 if quality == "bad" else 0.1)
            street_name, suffix = street.rsplit(" ", 1)
            violations.append(dict(
                case_no=f"V{len(violations) + 1:07d}", ap_case_defn_key=str(rng.randint(1000, 9999)),
                status_dttm=dt.strftime("%Y-%m-%d %H:%M:%S"), status="Open" if is_open else "Closed",
                code=code, value="", description=desc,
                # violations spell suffixes out sometimes: exercises normalization
                violation_stno=st_num, violation_sthigh="",
                violation_street=street_name.title(),
                violation_suffix={"ST": "Street", "AVE": "Av", "RD": "Rd"}.get(suffix, suffix.title()),
                violation_city="Boston", violation_state="MA", violation_zip=zipc,
                ward=str(rng.randint(1, 22)), sam_id="", latitude="", longitude="", location="",
            ))

        # --- 311 requests: heat complaints in winter for bad buildings
        n_sr = {"bad": rng.randint(5, 18), "normal": rng.randint(0, 5), "good": rng.randint(0, 2),
                "condo": rng.randint(0, 4)}[quality]
        for _ in range(n_sr):
            reason, typ, title = rng.choice(SR_TYPES)
            if typ.startswith("Heat"):
                opened = winter_date(rng, rng.choice([2022, 2023, 2024, 2025]))
            else:
                opened = rand_date(rng, datetime(2022, 1, 1), now)
            closed = opened + timedelta(days=rng.randint(1, 60))
            requests.append(dict(
                case_enquiry_id=str(101004000000 + len(requests)),
                open_dt=opened.strftime("%Y-%m-%d %H:%M:%S"),
                closed_dt=closed.strftime("%Y-%m-%d %H:%M:%S") if closed < now else "",
                case_status="Closed" if closed < now else "Open",
                closure_reason="Case Resolved", case_title=title, subject="Inspectional Services",
                reason=reason, _type=typ, queue="ISD_Housing (INTERNAL)", department="ISD",
                location=f"{st_num} {street.title()}  Boston  MA  {zipc}",
                neighborhood=hood, location_street_name=f"{st_num} {street.title()}",
                location_zipcode=zipc, latitude="42.33", longitude="-71.09", source="Constituent Call",
            ))

    # Planted "side lot" (decision #10): SAM files an empty lot under the same
    # address as the house next to it, so number + street + ZIP points to two
    # lots. Only the house carries the address on its own tax record, so a
    # complaint there should match the house via 'home_address'.
    # Deterministic (no rng) so the rest of the sample data doesn't change.
    house_gis, house_num, house_street, house_zip, house_hood = next(
        (g, n, s, z, h) for g, n, s, z, h, _, _, _, q in lots if q == "normal")
    side_gis = "0999999000"
    assessment.append(dict(
        gis_id=side_gis, st_num="", st_num2="", st_name=house_street, city="BOSTON",
        zip_code=house_zip.lstrip("0"), yr_built="", yr_remodel="", num_bldgs="0",
        pid=side_gis, cm_id="", unit_num="", lu="RL", lu_desc="RESIDENTIAL LAND",
        _owner="SIDE LOT HOLDINGS LLC", mail_addressee="", mail_street_address="1 MAIN ST",
        mail_city="BOSTON", mail_state="MA", mail_zip_code="02108", own_occ="N",
        res_units="0", total_value="150000"))
    sam.append(dict(sam_address_id=str(sam_counter), full_address=f"{house_num} {house_street.title()}",
                    street_number=house_num, full_street_name=house_street.title(), unit="",
                    zip_code=house_zip, mailing_neighborhood=house_hood, building_id=side_gis,
                    parcel_id=side_gis))
    sam_counter += 1
    requests.append(dict(case_enquiry_id="101008888888", open_dt="2025-01-15 09:00:00", closed_dt="",
                         case_status="Open", closure_reason="", case_title="Heat complaint",
                         subject="Inspectional Services", reason="Housing", _type="Heat - Excessive  Insufficient",
                         queue="ISD_Housing (INTERNAL)", department="ISD",
                         location=f"{house_num} {house_street.title()}  Boston  MA  {house_zip}",
                         neighborhood=house_hood, location_street_name=f"{house_num} {house_street.title()}",
                         location_zipcode=house_zip, latitude="42.33", longitude="-71.09",
                         source="Constituent Call"))
    print(f"planted side lot {side_gis} sharing {house_num} {house_street} with house {house_gis}")

    # a few unmatched / messy records, like real data has
    requests.append(dict(case_enquiry_id="101009999999", open_dt="2024-03-01 10:00:00", closed_dt="",
                         case_status="Open", closure_reason="", case_title="Rodent activity",
                         subject="Inspectional Services", reason="Environmental Services", _type="Rodent Activity",
                         queue="", department="ISD", location="INTERSECTION of Gordon St & Commonwealth Ave  Boston  MA",
                         neighborhood="Allston", location_street_name="INTERSECTION Gordon St & Commonwealth Ave",
                         location_zipcode="", latitude="", longitude="", source="Citizens Connect App"))

    tables = {
        "assessment": pd.DataFrame(assessment),
        "sam_addresses": pd.DataFrame(sam),
        "violations": pd.DataFrame(violations),
        "service_requests": pd.DataFrame(requests),
    }
    for name, df in tables.items():
        d = out / "raw" / name
        d.mkdir(parents=True, exist_ok=True)
        df = df.astype(str)  # raw layer is all text, same as the real ingest
        df.to_parquet(d / "sample.parquet", index=False)
        print(f"{name:18s} {len(df):6d} rows -> {d / 'sample.parquet'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="data_sample", help="output data directory")
    build(Path(p.parse_args().out))
