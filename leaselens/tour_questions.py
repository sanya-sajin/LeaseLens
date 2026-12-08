"""Turn a building's record into questions worth asking on the tour.

Pure functions over plain dicts, so they're easy to unit test and tweak.
Each question carries the evidence behind it, so the renter can say
"the city has 5 no-heat complaints on file for this address" instead of
a vague "is the heat ok?".
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Question:
    topic: str
    question: str
    evidence: str
    severity: int  # 3 = ask first, 1 = nice to ask


def _n(lot: dict, category: str) -> int:
    return int(lot.get(f"viol_{category}_recent") or 0) + int(lot.get(f"req_{category}_recent") or 0)


def tour_questions(lot: dict, landlord: dict | None = None, recent_years: int = 3) -> list[Question]:
    qs: list[Question] = []
    window = f"in the last {recent_years} years"

    heat = _n(lot, "heat")
    winters = int(lot.get("winters_with_heat_complaints") or 0)
    if heat:
        qs.append(Question(
            "Heat",
            "How is the unit heated, who controls the thermostat, and what was fixed after the heat complaints?",
            f"{heat} heat-related record(s) {window}"
            + (f", in {winters} different winters" if winters > 1 else "") + ".",
            3 if winters > 1 or heat >= 3 else 2,
        ))

    pests = _n(lot, "pests")
    if pests:
        qs.append(Question(
            "Pests",
            "When was the building last treated for pests, and is there an ongoing exterminator contract?",
            f"{pests} rodent/pest record(s) {window}.",
            3 if pests >= 3 else 2,
        ))

    mold = _n(lot, "mold_water")
    if mold:
        qs.append(Question(
            "Leaks / mold",
            "Any past leaks or mold in this unit? (Look under sinks, around windows and at bathroom ceilings.)",
            f"{mold} leak/mold/dampness record(s) {window}.",
            2,
        ))

    fire = _n(lot, "fire_safety")
    if fire:
        qs.append(Question(
            "Fire safety",
            "Are there working smoke and CO detectors in every bedroom, and two ways out of the unit?",
            f"{fire} fire-safety or exit record(s) {window}.",
            3,
        ))

    structural = _n(lot, "structural")
    if structural:
        qs.append(Question(
            "Structure",
            "Have the porches, stairs and railings been repaired? Ask to see them.",
            f"{structural} structural/unsafe record(s) {window}.",
            3 if structural >= 2 else 2,
        ))

    permits = _n(lot, "permits")
    if permits:
        qs.append(Question(
            "Renovations",
            "Was the recent renovation done with permits?",
            f"{permits} unpermitted-work violation(s) {window}.",
            1,
        ))

    open_v = int(lot.get("violations_open") or 0)
    if open_v:
        qs.append(Question(
            "Open violations",
            "Have the open city violations been fixed, and has the city re-inspected?",
            f"{open_v} violation(s) still listed as open.",
            3 if open_v >= 3 else 2,
        ))

    if landlord:
        pct = landlord.get("landlord_issue_percentile")
        n_bld = int(landlord.get("n_buildings") or 0)
        if pct is not None and pct >= 0.8 and n_bld >= 3:
            qs.append(Question(
                "Landlord",
                "How are repairs requested and how fast are they handled? Ask current tenants if you can.",
                f"By issues per unit, this owner's {n_bld} buildings rank among the worst "
                f"{max(1, round((1 - pct) * 100))}% of Boston landlords.",
                3,
            ))
        if int(landlord.get("n_owner_names") or 0) > 1:
            qs.append(Question(
                "Who you'd deal with",
                "Who manages the building day to day? Get the manager's name and contact in the lease.",
                f"The owner appears to operate under {landlord['n_owner_names']} different names.",
                1,
            ))

    return sorted(qs, key=lambda q: -q.severity)
