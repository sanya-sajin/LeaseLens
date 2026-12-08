"""Turn a parsed address into candidate buildings ("Did you mean...?")."""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
from rapidfuzz import fuzz, process

from leaselens.address import ParsedAddress


@dataclass
class Candidate:
    display_address: str
    lot_id: str
    unit: str | None
    unit_pid: str | None
    zip5: str | None
    neighborhood: str | None
    score: float  # 100 = exact


def find_candidates(con: duckdb.DuckDBPyConnection, parsed: ParsedAddress, limit: int = 5) -> list[Candidate]:
    if not parsed.ok:
        return []
    # same cleanup the pipeline used on the city's records
    street_norm = con.execute("select norm_street(?)", [parsed.street]).fetchone()[0]

    rows = con.execute(
        """
        select display_address, lot_id, unit, unit_pid, zip5, neighborhood, street_norm
        from mart_address_search
        where street_number = ?
        """,
        [parsed.number],
    ).fetchall()
    if not rows:
        return []

    def to_candidate(r, score: float) -> Candidate:
        return Candidate(r[0], r[1], r[2], r[3], r[4], r[5], score)

    # 1) exact street match
    exact = [r for r in rows if r[6] == street_norm]
    if exact:
        scored = []
        for r in exact:
            s = 100.0
            if parsed.zip5 and r[4] and r[4] != parsed.zip5:
                s -= 15  # same street name, other neighborhood
            if parsed.unit:
                s += 5 if (r[2] or "").upper() == parsed.unit else -3
            elif r[2]:
                s -= 2  # prefer the building row when no unit was given
            scored.append(to_candidate(r, s))
        if parsed.unit:
            # the exact unit exists: don't make the user choose among other units
            same_unit = [c for c in scored if (c.unit or "").upper() == parsed.unit]
            if same_unit:
                scored = same_unit
        return _dedupe(sorted(scored, key=lambda c: -c.score))[:limit]

    # 2) fuzzy: typos like "Hemmenway" or "Comm Ave"
    streets = sorted({r[6] for r in rows})
    best = process.extract(street_norm, streets, scorer=fuzz.WRatio, limit=3, score_cutoff=70)
    out = []
    for street, score, _ in best:
        for r in rows:
            if r[6] == street and (not parsed.unit or not r[2] or r[2].upper() == parsed.unit):
                out.append(to_candidate(r, float(score)))
    return _dedupe(sorted(out, key=lambda c: -c.score))[:limit]


def _dedupe(cands: list[Candidate]) -> list[Candidate]:
    seen, out = set(), []
    for c in cands:
        key = (c.lot_id, c.unit)
        if key not in seen:
            seen.add(key)
            out.append(c)
    return out
