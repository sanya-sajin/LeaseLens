import { Suspense } from "react";
import { SearchBox } from "@/components/search-box";
import { SiteFooter, SiteHeader } from "@/components/brand";
import { ExampleFile } from "@/components/example-file";
import { getSiteStats } from "@/lib/queries";
import { fmt } from "@/lib/format";

const EXAMPLES = ["45 Hemenway St", "45 hemmenway street, apt 3"];

async function Stats() {
  const stats = await getSiteStats();
  if (!stats) return null;
  return (
    <p className="mt-12 text-sm text-slate-muted tabular">
      {fmt.format(stats.buildings)} buildings · {fmt.format(stats.records)} records · updated{" "}
      {new Date(stats.loadedAt).toLocaleDateString("en-US", { month: "long", day: "numeric", timeZone: "America/New_York" })}
    </p>
  );
}

export default function Home() {
  return (
    <>
      <div className="bg-slate text-slate-foreground">
        <SiteHeader />
        <main id="main" className="band pb-14 pt-10 sm:pb-20 sm:pt-14">
          <div className="measure grid grid-cols-1 items-center gap-12 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)] lg:gap-16">
            <div>
            <h1 className="max-w-[16ch] text-[40px] font-bold leading-[1.04] sm:text-[56px]">
              Look up a Boston rental before you sign.
            </h1>
            <p className="mt-5 max-w-[58ch] text-lg text-slate-muted">
              Code violations, housing complaints and who really owns the building, from the city&apos;s own
              records. Free, no account.
            </p>
            <div className="mt-8 max-w-[760px]">
              <SearchBox autoFocus />
              <p className="mt-4 flex flex-wrap gap-x-4 gap-y-2 text-[15px] text-slate-muted">
                <span>Try</span>
                {EXAMPLES.map((ex) => (
                  <a
                    key={ex}
                    href={`/search?q=${encodeURIComponent(ex)}`}
                    className="text-slate-foreground underline decoration-slate-muted/50 underline-offset-4 hover:decoration-slate-foreground"
                  >
                    {ex}
                  </a>
                ))}
                <span>or paste a whole listing.</span>
              </p>
            </div>
            <Suspense fallback={<p className="mt-12 h-5" />}>
              <Stats />
            </Suspense>
            </div>
            <ExampleFile />
          </div>
        </main>
      </div>

      <section aria-labelledby="what" className="band py-16 sm:py-20">
        <div className="measure">
          <h2 id="what" className="max-w-[22ch] text-3xl font-bold leading-tight sm:text-4xl">
            Every building gets a file.
          </h2>
          <p className="mt-3 max-w-[60ch] text-muted-foreground">
            The city keeps these records in separate datasets that don&apos;t share a key. LeaseLens joins them, building
            by building, and writes down what they say.
          </p>

          <div className="mt-10 grid grid-cols-1 gap-5 md:grid-cols-3">
            <article className="rounded-xl border p-6">
              <h3 className="text-lg font-semibold">Who really owns it</h3>
              <p className="mt-1 text-[15px] text-muted-foreground">One landlord, many LLCs, linked.</p>
              <div className="mt-6 space-y-3 text-[15px]">
                <p>
                  <b>Example Holdings LLC</b> is linked to <b>23 buildings</b> in Boston, under 6 company names.
                </p>
                <p className="text-muted-foreground">
                  Their buildings have more recent issues than 81% of comparable ones.
                </p>
                <p className="text-[13px] text-muted-foreground">
                  Private individuals are never named.
                </p>
              </div>
            </article>

            <article className="rounded-xl border p-6">
              <h3 className="text-lg font-semibold">What&apos;s been reported</h3>
              <p className="mt-1 text-[15px] text-muted-foreground">Violations and 311 complaints, by kind.</p>
              <table className="mt-6 w-full text-[15px] tabular">
                <thead className="text-left text-[13px] text-muted-foreground">
                  <tr>
                    <th className="pb-2 font-medium">Last 3 years</th>
                    <th className="pb-2 text-right font-medium">Violations</th>
                    <th className="pb-2 text-right font-medium">Complaints</th>
                  </tr>
                </thead>
                <tbody>
                  {[["Heat", 2, 6], ["Pests", 0, 2], ["Mold & water", 0, 2], ["Fire safety", 0, 2]].map(([k, v, r]) => (
                    <tr key={k} className="border-t">
                      <td className="py-2.5">{k}</td>
                      <td className="py-2.5 text-right">{v}</td>
                      <td className="py-2.5 text-right">{r}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </article>

            <article className="rounded-xl border p-6">
              <h3 className="text-lg font-semibold">Questions for the tour</h3>
              <p className="mt-1 text-[15px] text-muted-foreground">Written from the evidence, with the evidence.</p>
              <ol className="mt-6 space-y-4 text-[15px]">
                <li>
                  <p className="font-medium">How is the unit heated, and what was fixed after the heat complaints?</p>
                  <p className="text-[13px] text-muted-foreground">8 heat-related records, in 2 different winters.</p>
                </li>
                <li>
                  <p className="font-medium">Who manages the building day to day?</p>
                  <p className="text-[13px] text-muted-foreground">The owner uses 4 different company names.</p>
                </li>
              </ol>
            </article>
          </div>
          <p className="mt-4 text-[13px] text-muted-foreground">Example figures, for illustration.</p>
        </div>
      </section>

      <section aria-labelledby="how" className="band border-t bg-muted/50 py-16 sm:py-20">
        <div className="measure grid grid-cols-1 gap-10 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
          <div>
            <h2 id="how" className="max-w-[20ch] text-3xl font-bold leading-tight sm:text-4xl">
              Rebuilt from public records every night.
            </h2>
            <p className="mt-3 max-w-[52ch] text-muted-foreground">
              A pipeline downloads four city datasets, matches 98.9% of violations and 98% of housing complaints to a
              building, links owners that share a mailing address, and runs dozens of data checks. Nothing reaches this
              site unless every check passes.
            </p>
            <a
              href="https://sanya-sajin.github.io/LeaseLens/"
              className="mt-6 inline-flex h-11 items-center rounded-lg border bg-background px-4 font-medium hover:bg-accent"
            >
              See last night&apos;s build
            </a>
          </div>
          <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border bg-border">
            {[
              ["Property assessment", "who owns each parcel"],
              ["Street addresses", "the city's official list"],
              ["Code violations", "Inspectional Services"],
              ["311 requests", "heat, pests, mold, more"],
            ].map(([k, v]) => (
              <div key={k} className="bg-background p-5">
                <dt className="font-semibold">{k}</dt>
                <dd className="text-[15px] text-muted-foreground">{v}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>
      <SiteFooter />
    </>
  );
}
