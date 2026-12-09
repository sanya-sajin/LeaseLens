// Every database read the site makes, in one file, so it's easy to see
// (and index for) exactly what the website asks Postgres.
//
// Caching: each function starts with "use cache" + cacheLife("hours"). Next.js
// keeps the result (keyed by the arguments) and serves it for up to an hour
// before asking Postgres again. The data only changes once a night.
import "server-only";
import { cacheLife } from "next/cache";
import { sql } from "./db";
import type { ParsedAddress } from "./address";
import { CATEGORIES, type CategoryKey } from "./categories";

export type SearchHit = {
  lot_id: string;
  address: string;
  zip5: string | null;
  neighborhood: string | null;
  building_type: string | null;
  exact: boolean;      // street name matched exactly (after cleanup)
  unit: string | null; // the unit the visitor typed, if this building has it
};

/**
 * Buildings matching a typed address. The house number must match exactly;
 * the street may be exact, a prefix (still typing) or a near-spelling
 * (trigram similarity, served by the pg_trgm index on street_norm).
 */
export async function searchAddresses(p: ParsedAddress, limit = 8): Promise<SearchHit[]> {
  "use cache";
  cacheLife("hours");
  if (!p.number || !p.street) return [];
  const db = sql();
  return await db<SearchHit[]>`
    with q as (select app.norm_street(${p.street}) as street)
    select s.lot_id,
           coalesce(l.address, min(s.display_address)) as address,
           s.zip5,
           coalesce(l.neighborhood, min(s.neighborhood)) as neighborhood,
           l.building_type,
           bool_or(s.street_norm = q.street) as exact,
           max(s.unit) filter (where upper(s.unit) = ${p.unit ?? ""}) as unit
    from app.address_search s
    cross join q
    left join app.lots l on l.lot_id = s.lot_id
    where s.street_number = ${p.number}
      and (s.street_norm = q.street
           or s.street_norm like q.street || '%'
           or s.street_norm % q.street)
    group by s.lot_id, l.address, s.zip5, l.neighborhood, l.building_type
    order by bool_or(s.street_norm = q.street) desc,
             (s.zip5 is not distinct from ${p.zip5}) desc,
             max(similarity(s.street_norm, q.street)) desc,
             address
    limit ${limit}`;
}

export type Building = {
  lot_id: string;
  address: string;
  zip5: string | null;
  neighborhood: string | null;
  building_type: string | null;
  land_use_desc: string | null;
  is_condo: boolean;
  n_condo_units: number;
  res_units: number | null;
  year_built: number | null;
  owner_name: string | null;
  owner_occupied: boolean;
  network_id: string | null;
  top_network_unit_share: number | null;
  violations_total: number;
  violations_open: number;
  violations_recent: number;
  requests_total: number;
  requests_recent: number;
  recent_issues: number;
  winters_with_heat_complaints: number;
  last_violation_at: Date | null;
  last_request_at: Date | null;
  issue_percentile: number | null;
  peer_group_size: number | null;
  recent: Record<CategoryKey, { violations: number; requests: number }>;
};

export async function getBuilding(lotId: string): Promise<Building | null> {
  "use cache";
  cacheLife("hours");
  const db = sql();
  const [row] = await db`select * from app.lots where lot_id = ${lotId}`;
  if (!row) return null;
  const recent = Object.fromEntries(
    CATEGORIES.map(({ key }) => [
      key,
      { violations: Number(row[`viol_${key}_recent`] ?? 0), requests: Number(row[`req_${key}_recent`] ?? 0) },
    ]),
  ) as Building["recent"];
  return { ...(row as unknown as Building), recent };
}

export type OwnerNetwork = {
  network_id: string;
  network_name: string;
  n_owner_names: number;
  n_individual_names: number;
  n_buildings: number;
  n_ranked_buildings: number;
  landlord_issue_percentile: number | null;
};

export async function getOwnerNetwork(networkId: string): Promise<OwnerNetwork | null> {
  "use cache";
  cacheLife("hours");
  const db = sql();
  const [row] = await db<OwnerNetwork[]>`
    select network_id, network_name, n_owner_names, n_individual_names,
           n_buildings, n_ranked_buildings, landlord_issue_percentile
    from app.owner_networks where network_id = ${networkId}`;
  return row ?? null;
}

export type SiteStats = { buildings: number; records: number; loadedAt: Date };

async function loadSiteStats(): Promise<SiteStats | null> {
  "use cache";
  cacheLife("hours");
  const db = sql();
  const [row] = await db<{ row_counts: Record<string, number>; loaded_at: Date }[]>`
    select row_counts, loaded_at from meta.load_runs order by loaded_at desc limit 1`;
  if (!row) return null;
  return { buildings: row.row_counts.lots, records: row.row_counts.events, loadedAt: row.loaded_at };
}

/** Numbers for the home page, or null if the database can't be reached
 *  (errors are thrown inside the cached function, so a failure is never cached). */
export async function getSiteStats(): Promise<SiteStats | null> {
  try {
    return await loadSiteStats();
  } catch (err) {
    console.error("getSiteStats failed:", (err as Error).name);
    return null;
  }
}
