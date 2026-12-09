import type { Metadata } from "next";
import { Suspense } from "react";
import { notFound } from "next/navigation";
import { SearchBox } from "@/components/search-box";
import { SiteFooter, SiteHeader } from "@/components/brand";
import { PeerStanding } from "@/components/peer-standing";
import { getBuilding, getOwnerNetwork } from "@/lib/queries";
import { CATEGORIES } from "@/lib/categories";
import { verdict } from "@/lib/verdict";
import { fmt, monthYear, plural } from "@/lib/format";

type Props = { params: Promise<{ lotId: string }>; searchParams: Promise<{ unit?: string }> };

const isLotId = (s: string) => /^\d{10}$/.test(s);

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { lotId } = await params;
  const b = isLotId(lotId) ? await getBuilding(lotId) : null;
  if (!b) return { title: "Building not found" };
  const v = verdict(b);
  return {
    title: b.address,
    description: [v.headline, v.comparison].filter(Boolean).join(" "),
  };
}

// The page is a static shell (search box, footer) that ships instantly, with
// the report streamed in once its (cached) data is ready.
export default function BuildingPage(props: Props) {
  return (
    <>
      <Suspense fallback={<ReportSkeleton />}>
        <Report {...props} />
      </Suspense>
      <div className="band border-t bg-muted/50 py-8">
        <div className="measure max-w-[760px]">
          <p className="mb-3 text-[15px] font-medium">Look up another place</p>
          <SearchBox size="md" />
        </div>
      </div>
      <SiteFooter />
    </>
  );
}

function ReportSkeleton() {
  return (
    <>
      <div className="bg-slate text-slate-foreground">
        <SiteHeader />
        <div className="band pb-14 pt-10" aria-busy="true" aria-label="Loading the report">
          <div className="measure">
            <div className="h-4 w-64 max-w-full animate-pulse rounded bg-white/10" />
            <div className="mt-4 h-12 w-[28rem] max-w-full animate-pulse rounded bg-white/10" />
            <div className="mt-4 h-4 w-48 animate-pulse rounded bg-white/10" />
          </div>
        </div>
      </div>
      <div className="band flex-1 py-14">
        <div className="measure space-y-4">
          <div className="h-9 w-[32rem] max-w-full animate-pulse rounded bg-muted" />
          <div className="h-5 w-[40rem] max-w-full animate-pulse rounded bg-muted" />
        </div>
      </div>
    </>
  );
}

async function Report({ params, searchParams }: Props) {
  const { lotId } = await params;
  const { unit } = await searchParams;
  if (!isLotId(lotId)) notFound();
  const b = await getBuilding(lotId);
  if (!b) notFound();
  const network = b.network_id ? await getOwnerNetwork(b.network_id) : null;
  const v = verdict(b);

  // "Dorchester, three-family home built in 1905" / "Fenway, condo building with 12 units"
  const kind = (b.building_type ?? b.land_use_desc ?? "building").toLowerCase();
  const facts =
    [b.neighborhood, kind].filter(Boolean).join(", ") +
    (b.year_built && b.year_built > 1700 ? ` built in ${b.year_built}` : "") +
    (b.is_condo && b.n_condo_units ? `, ${plural(b.n_condo_units, "unit")}` : "");

  const rows = CATEGORIES.map((c) => ({ ...c, ...b.recent[c.key] })).filter((r) => r.violations + r.requests > 0);

  return (
    <>
      <div className="bg-slate text-slate-foreground">
        <SiteHeader />
        <header className="band pb-10 pt-6 sm:pb-14 sm:pt-10">
          <div className="measure">
            <p className="text-[15px] text-slate-muted">{facts.charAt(0).toUpperCase() + facts.slice(1)}</p>
            <h1 className="mt-2 text-[36px] font-bold leading-[1.05] sm:text-[52px]">
              {b.address}
              {unit && <span className="text-slate-muted">, unit {unit}</span>}
            </h1>
            <p className="mt-3 text-[15px] text-slate-muted">
              {b.is_condo
                ? "Condo building: each unit has its own owner."
                : b.owner_name
                  ? <>Owner: <span className="text-slate-foreground">{b.owner_name}</span>{b.owner_occupied ? " (lives there)" : ""}</>
                  : null}
            </p>
          </div>
        </header>
      </div>

      <main id="main" className="band flex-1 py-10 sm:py-14">
        <div className="measure grid grid-cols-1 gap-10 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] lg:gap-14">
          <section aria-labelledby="verdict">
            <h2 id="verdict" className="text-[28px] font-bold leading-tight sm:text-[34px]">{v.headline}</h2>
            <p className="mt-3 max-w-[60ch] text-lg">
              {[v.detail, v.comparison, v.theme].filter(Boolean).join(" ")}
            </p>
            {b.issue_percentile != null && b.building_type && (
              <PeerStanding
                percentile={b.issue_percentile}
                buildingType={b.building_type}
                peerCount={b.peer_group_size}
                className="mt-8 max-w-[560px]"
              />
            )}
            {v.total === 0 && (
              <p className="mt-6 max-w-[60ch] text-[15px] text-muted-foreground">
                No record doesn&apos;t mean no problem: many issues are never reported to the city. Ask on the tour anyway.
              </p>
            )}
          </section>

          <section aria-labelledby="reported" className="rounded-xl border p-6">
            <h2 id="reported" className="text-lg font-semibold">What&apos;s been reported</h2>
            <p className="text-[15px] text-muted-foreground">Last 3 years, by kind.</p>
            {rows.length ? (
              <table className="mt-5 w-full text-[15px] tabular">
                <thead className="text-left text-[13px] text-muted-foreground">
                  <tr>
                    <th className="pb-2 font-medium">Kind</th>
                    <th className="pb-2 text-right font-medium">Violations</th>
                    <th className="pb-2 text-right font-medium">Complaints</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.key} className="border-t">
                      <td className="py-2.5">{r.label}</td>
                      <td className="py-2.5 text-right">{r.violations}</td>
                      <td className="py-2.5 text-right">{r.requests}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="mt-5 text-[15px]">Nothing in the last 3 years.</p>
            )}
            <dl className="mt-6 grid grid-cols-2 gap-4 border-t pt-5 text-[15px] tabular">
              <div>
                <dt className="text-[13px] text-muted-foreground">Open violations</dt>
                <dd className="font-heading text-2xl font-semibold">{fmt.format(b.violations_open)}</dd>
              </div>
              <div>
                <dt className="text-[13px] text-muted-foreground">All-time records</dt>
                <dd className="font-heading text-2xl font-semibold">{fmt.format(b.violations_total + b.requests_total)}</dd>
              </div>
              {b.winters_with_heat_complaints > 0 && (
                <div className="col-span-2">
                  <dt className="text-[13px] text-muted-foreground">Winters with heat complaints</dt>
                  <dd>{b.winters_with_heat_complaints}</dd>
                </div>
              )}
              {(b.last_violation_at || b.last_request_at) && (
                <div className="col-span-2">
                  <dt className="text-[13px] text-muted-foreground">Most recent record</dt>
                  <dd>{monthYear([b.last_violation_at, b.last_request_at].filter(Boolean).map((d) => new Date(d!)).sort((a, z) => +z - +a)[0])}</dd>
                </div>
              )}
            </dl>
          </section>

          {network && network.n_buildings > 1 && (
            <section aria-labelledby="owner" className="lg:col-span-2">
              <h2 id="owner" className="text-2xl font-bold">Who owns it</h2>
              <p className="mt-2 max-w-[65ch]">
                {network.network_name === "Individual owner" ? "This owner" : <b>{network.network_name}</b>} is linked to{" "}
                {plural(network.n_buildings, "building")} in Boston
                {network.n_owner_names > 1 ? `, under ${plural(network.n_owner_names, "different name")}` : ""}.
                {network.landlord_issue_percentile != null &&
                  ` On average, their buildings have more recent issues than ${Math.round(network.landlord_issue_percentile * 100)}% of comparable buildings.`}
              </p>
              <p className="mt-2 text-[13px] text-muted-foreground">
                Linked through shared tax-bill mailing addresses. Treat it as a lead, not a legal finding.
              </p>
            </section>
          )}
        </div>
      </main>
    </>
  );
}
