// Pull a street address out of whatever a person pastes: a clean address,
// a messy one, or a whole listing. Ported from leaselens/address.py (same
// test cases in address.test.ts). This only FINDS the address; cleaning the
// street name ("Street" -> "ST") happens in Postgres with app.norm_street(),
// the same rules the pipeline used (decisions #4 and #13).

const SUFFIX_WORDS =
  "street|st|avenue|ave|av|road|rd|place|pl|terrace|ter|terr|boulevard|blvd|" +
  "parkway|pkwy|square|sq|court|ct|drive|dr|lane|ln|highway|hwy|circle|cir|" +
  "park|pk|wharf|whf|row|way|plaza|plz|broadway";

// number, optional range/letter, then 0-4 words and a street suffix
const STREET_RE = new RegExp(
  String.raw`\b(?<number>\d{1,5}[A-Za-z]?(?:\s*-\s*\d{1,5}[A-Za-z]?)?)\s+` +
    String.raw`(?<street>(?:[A-Za-z0-9.'’]+\s+){0,4}?(?:${SUFFIX_WORDS}))\b\.?`,
  "i",
);
const UNIT_RE = /(?:\b(?:apt|apartment|unit|ste|suite|fl|floor)\.?\s*|#\s*)(?<unit>[A-Za-z0-9-]{1,6})\b/i;
const ZIP_RE = /\b(02\d{3})(?:-\d{4})?\b/;
// While someone is still typing ("45 hemen"): a number, then the start of a street.
const PARTIAL_RE = /^\s*(?<number>\d{1,5})[A-Za-z]?(?:\s*-\s*\d{1,5}[A-Za-z]?)?\s+(?<street>[A-Za-z][A-Za-z0-9.'’ ]{1,40}?)\s*(?:[,#]|\bapt\b|\bunit\b|$)/i;

export type ParsedAddress = {
  number: string | null;
  street: string | null;
  unit: string | null;
  zip5: string | null;
  /** true when the street ended in a suffix (a complete address) */
  complete: boolean;
};

export function parseAddress(text: string): ParsedAddress {
  const raw = (text ?? "").trim().slice(0, 2000);
  const zip = ZIP_RE.exec(raw)?.[1] ?? null;
  const m = STREET_RE.exec(raw);
  if (m?.groups) {
    const number = m.groups.number.match(/\d+/)![0]; // "10-12" -> "10"
    const street = m.groups.street.replace(/\s+/g, " ").trim();
    const rest = raw.slice(m.index + m[0].length);
    const u = UNIT_RE.exec(rest.slice(0, 40)) ?? UNIT_RE.exec(raw);
    return { number, street, unit: u?.groups?.unit.toUpperCase() ?? null, zip5: zip, complete: true };
  }
  const p = PARTIAL_RE.exec(raw);
  if (p?.groups) {
    const u = UNIT_RE.exec(raw);
    return { number: p.groups.number, street: p.groups.street.trim(), unit: u?.groups?.unit.toUpperCase() ?? null, zip5: zip, complete: false };
  }
  return { number: null, street: null, unit: null, zip5: zip, complete: false };
}
