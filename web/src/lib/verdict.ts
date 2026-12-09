// Turns a building's numbers into the plain-English verdict at the top of
// its report (docs/site_design.md, "answer in five seconds"). Pure function,
// unit tested in verdict.test.ts.
import { CATEGORIES, type CategoryKey } from "./categories";
import { peersLabel, plural } from "./format";

export type VerdictInput = {
  violations_recent: number;
  requests_recent: number;
  issue_percentile: number | null;
  building_type: string | null;
  recent: Record<CategoryKey, { violations: number; requests: number }>;
};

export type Standing = "fewer" | "typical" | "more";

export function standing(p: number | null): Standing | null {
  if (p == null) return null;
  if (p >= 0.75) return "more";
  if (p < 0.25) return "fewer";
  return "typical";
}

export function verdict(b: VerdictInput, years = 3) {
  const total = b.violations_recent + b.requests_recent;
  const s = standing(b.issue_percentile);
  const peers = b.building_type ? peersLabel(b.building_type) : null;

  const headline =
    total === 0
      ? `No code violations or housing complaints in the last ${years} years.`
      : `${plural(total, "issue")} reported in the last ${years} years.`;

  const detail =
    total === 0
      ? null
      : `${plural(b.violations_recent, "code violation")} and ${plural(b.requests_recent, "housing complaint")} to the city.`;

  // percent_rank() = the share of same-type buildings with FEWER recent issues
  const comparison =
    b.issue_percentile == null || !peers
      ? null
      : total === 0
        ? `That puts it with the cleanest ${peers} in Boston.`
        : `${Math.round(b.issue_percentile * 100)}% of Boston ${peers} have fewer.`;

  const top = CATEGORIES.map((c) => ({ ...c, n: b.recent[c.key].violations + b.recent[c.key].requests }))
    .filter((c) => c.n > 0)
    .sort((a, z) => z.n - a.n)[0];
  const theme = top && total >= 3 && top.n / total >= 0.4 ? `Most were about ${top.label.toLowerCase()}.` : null;

  return { total, standing: s, headline, detail, comparison, theme };
}
