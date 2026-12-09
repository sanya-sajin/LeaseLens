// Small formatting helpers, so every page says things the same way.
export const fmt = new Intl.NumberFormat("en-US");

export function plural(n: number, one: string, many = `${one}s`) {
  return `${fmt.format(n)} ${n === 1 ? one : many}`;
}

/** "Three-family home" -> "three-family homes"; "Condo building" -> "condo buildings" */
export function peersLabel(buildingType: string) {
  const lower = buildingType.charAt(0).toLowerCase() + buildingType.slice(1);
  // "Apartment building (7+ units)" -> "apartment buildings (7+ units)"
  return lower.replace(/^(\S+(?: \S+)?? ?(?:home|building|housing|commercial))/, (m) =>
    m.endsWith("housing") || m.endsWith("commercial") ? m : `${m}s`,
  );
}

export function monthYear(d: Date | string | null) {
  if (!d) return null;
  return new Date(d).toLocaleDateString("en-US", { month: "short", year: "numeric", timeZone: "America/New_York" });
}
