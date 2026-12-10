import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import { redirect } from "next/navigation";
import { SearchBox } from "@/components/search-box";
import { buildingHref } from "@/lib/links";
import { SiteFooter, SiteHeader } from "@/components/brand";
import { parseAddress } from "@/lib/address";
import { searchAddresses } from "@/lib/queries";
import { placeLine } from "@/lib/format";

export const metadata: Metadata = { title: "Search", robots: { index: false } };

type Props = { searchParams: Promise<{ q?: string }> };

export default function SearchPage(props: Props) {
  return (
    <Suspense
      fallback={
        <div className="bg-slate text-slate-foreground">
          <SiteHeader />
          <div className="band pb-8 pt-4"><div className="measure h-12 max-w-[760px]" /></div>
        </div>
      }
    >
      <Results {...props} />
    </Suspense>
  );
}

async function Results({ searchParams }: Props) {
  const q = ((await searchParams).q ?? "").slice(0, 2000);
  const parsed = parseAddress(q);
  const hits = q ? await searchAddresses(parsed, 12) : [];

  // One exact match: skip the list and open the report.
  const exact = hits.filter((h) => h.exact);
  if (exact.length === 1) redirect(buildingHref(exact[0]));

  return (
    <>
      <div className="bg-slate text-slate-foreground">
        <SiteHeader />
        <div className="band pb-8 pt-4">
          <div className="measure max-w-[760px]">
            <SearchBox defaultValue={q} size="md" />
          </div>
        </div>
      </div>
      <main id="main" className="band flex-1 py-10">
        <div className="measure">
          {!q ? (
            <p className="text-muted-foreground">Type an address above.</p>
          ) : !parsed.number ? (
            <Empty title="We couldn't find an address in that text.">
              Start with the house number and street, like <b>45 Hemenway St</b>. A unit (#3) and ZIP help too.
            </Empty>
          ) : hits.length === 0 ? (
            <Empty title={`No Boston building at ${parsed.number} ${parsed.street}.`}>
              Check the house number and the street name. LeaseLens covers the City of Boston only, not Cambridge,
              Somerville or Brookline.
            </Empty>
          ) : (
            <>
              <h1 className="text-2xl font-bold">
                {exact.length ? `${exact.length} buildings at that address` : "Did you mean…"}
              </h1>
              {exact.length > 1 && (
                <p className="mt-1 text-muted-foreground">Boston repeats street names across neighborhoods. Pick yours.</p>
              )}
              <ul className="mt-6 divide-y rounded-xl border">
                {hits.map((h) => (
                  <li key={`${h.lot_id}-${h.zip5}`}>
                    <Link href={buildingHref(h)} className="flex items-baseline justify-between gap-4 px-5 py-4 hover:bg-accent">
                      <span className="min-w-0">
                        <span className="block font-medium">
                          {h.address}
                          {h.unit && <span className="text-muted-foreground">, unit {h.unit}</span>}
                        </span>
                        <span className="block text-sm text-muted-foreground">
                          {placeLine(h.neighborhood, h.zip5, h.building_type)}
                        </span>
                      </span>
                      {!h.exact && <span className="shrink-0 text-sm text-muted-foreground">Closest spelling</span>}
                    </Link>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      </main>
      <SiteFooter />
    </>
  );
}

function Empty({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="max-w-[60ch]">
      <h1 className="text-2xl font-bold">{title}</h1>
      <p className="mt-2 text-muted-foreground">{children}</p>
    </div>
  );
}
