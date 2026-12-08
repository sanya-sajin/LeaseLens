"""Pull a street address out of whatever a person pastes.

People paste a clean address ("45 Hemenway St #3"), a messy one
("45 hemenway street, apt 3, boston ma 02115"), or a whole listing
("Sunny 3BR in Fenway! 45 Hemenway St Unit 3 · $3,900/mo ...").
We find the most address-like piece. Street cleanup (Street -> ST etc.)
happens later in SQL, via the same norm_street() the pipeline uses.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SUFFIX_WORDS = (
    "street|st|avenue|ave|av|road|rd|place|pl|terrace|ter|terr|boulevard|blvd|"
    "parkway|pkwy|square|sq|court|ct|drive|dr|lane|ln|highway|hwy|circle|cir|"
    "park|pk|wharf|whf|row|way|plaza|plz|broadway"
)

# number, optional range/letter, then 1-5 words ending in a street suffix
STREET_RE = re.compile(
    rf"\b(?P<number>\d{{1,5}}[A-Za-z]?(?:\s*-\s*\d{{1,5}}[A-Za-z]?)?)\s+"
    rf"(?P<street>(?:[A-Za-z0-9.'’]+\s+){{0,4}}?(?:{SUFFIX_WORDS}))\b\.?",
    re.IGNORECASE,
)
UNIT_RE = re.compile(r"(?:\b(?:apt|apartment|unit|ste|suite|fl|floor)\.?\s*|#\s*)(?P<unit>[A-Za-z0-9-]{1,6})\b", re.IGNORECASE)
ZIP_RE = re.compile(r"\b(02\d{3})(?:-\d{4})?\b")


@dataclass
class ParsedAddress:
    number: str | None
    street: str | None
    unit: str | None
    zip5: str | None
    raw: str

    @property
    def ok(self) -> bool:
        return bool(self.number and self.street)

    def label(self) -> str:
        parts = [self.number, self.street]
        if self.unit:
            parts.append(f"#{self.unit}")
        if self.zip5:
            parts.append(self.zip5)
        return " ".join(p for p in parts if p)


def parse_address(text: str) -> ParsedAddress:
    text = (text or "").strip()
    m = STREET_RE.search(text)
    number = street = unit = None
    if m:
        number = re.match(r"\d+", m.group("number")).group(0)  # "10-12" -> "10"
        street = re.sub(r"\s+", " ", m.group("street")).strip()
        rest = text[m.end():]
        u = UNIT_RE.search(rest[:40]) or UNIT_RE.search(text)
        unit = u.group("unit").upper() if u else None
    z = ZIP_RE.search(text)
    return ParsedAddress(number=number, street=street, unit=unit, zip5=z.group(1) if z else None, raw=text)
