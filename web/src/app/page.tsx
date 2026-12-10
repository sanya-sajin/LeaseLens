import { Suspense } from "react";
import { SearchBox } from "@/components/search-box";
import { SiteFooter, SiteHeader } from "@/components/brand";
import { ExampleFile } from "@/components/example-file";
import { getSiteStats } from "@/lib/queries";
import { fmt } from "@/lib/format";

const EXAMPLES = ["45 Hemenway St", "45 hemmenway street, apt 3"];

// The live pill: last night's numbers, with a pulsing green dot.
const pillClass =
  "rise inline-flex min-h-8 items-center gap-2 rounded-full border bg-card py-1.5 pl-2.5 pr-3 text-[13.5px] text-muted-foreground tabular";

async function Stats() {
  const stats = await getSiteStats();
  if (!stats) return null;
  return (
    <p className={pillClass}>
      <span aria-hidden className="live-dot size-[7px] rounded-full bg-[#5cc28a]" />
      {fmt.format(stats.buildings)} buildings, updated{" "}
      {new Date(stats.loadedAt).toLocaleDateString("en-US", { month: "long", day: "numeric", timeZone: "America/New_York" })}
    </p>
  );
}

export default function Home() {
  return (
    <>
      <SiteHeader />
      <main id="main" className="band pb-20 pt-12 sm:pb-28 sm:pt-20">
        <div className="measure grid grid-cols-1 items-center gap-14 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)] lg:gap-16">
          <div>
            <Suspense fallback={<p className={pillClass} />}>
              <Stats />
            </Suspense>
            <h1
              className="rise mt-6 max-w-[14ch] font-heading text-[46px] leading-[0.98] sm:text-[64px] lg:text-[80px]"
              style={{ "--d": 1 } as React.CSSProperties}
            >
              A background check for <em className="text-ember-gradient italic">Boston apartments.</em>
            </h1>
            <p className="rise mt-6 max-w-[46ch] text-lg leading-relaxed text-muted-foreground sm:text-[19px]" style={{ "--d": 2 } as React.CSSProperties}>
              Paste an address and see what a landlord won&apos;t tell you on the tour: <b className="font-semibold text-foreground">code violations</b>,{" "}
              <b className="font-semibold text-foreground">311 complaints</b> about heat, pests and leaks, and{" "}
              <b className="font-semibold text-foreground">who really owns it</b>.
            </p>
            <div className="rise mt-9 max-w-[640px]" style={{ "--d": 3 } as React.CSSProperties}>
              <SearchBox autoFocus />
              <p className="mt-4 flex flex-wrap gap-x-4 gap-y-2 text-[15px] text-muted-foreground">
                <span>Try</span>
                {EXAMPLES.map((ex) => (
                  <a
                    key={ex}
                    href={`/search?q=${encodeURIComponent(ex)}`}
                    className="text-foreground underline decoration-line underline-offset-4 transition-colors hover:decoration-ember"
                  >
                    {ex}
                  </a>
                ))}
                <span>or paste a whole listing.</span>
              </p>
            </div>
          </div>
          <ExampleFile />
        </div>
      </main>

      <section aria-labelledby="what" className="band border-t py-20 sm:py-28">
        <div className="measure">
          <h2 id="what" className="max-w-[22ch] text-4xl leading-tight sm:text-5xl">
            Every building gets a file.
          </h2>
          <p className="mt-3 max-w-[60ch] text-muted-foreground">
            The city keeps these records in separate datasets that don&apos;t share a key. LeaseLens joins them, building
            by building, and writes down what they say.
          </p>

          {/* A spec sheet: each part of a report gets a row, explanation left, specimen right. */}
          <div className="panel mt-12 divide-y px-6 sm:px-8">
            <Row title="What's been reported" text="Code violations and 311 complaints from the last three years, sorted by kind, with every record one tap away.">
              <table className="w-full max-w-[420px] text-[15px] tabular">
                <thead className="text-left text-[13px] text-muted-foreground">
                  <tr>
                    <th className="pb-2 font-medium">Kind</th>
                    <th className="pb-2 text-right font-medium">Violations</th>
                    <th className="pb-2 text-right font-medium">Complaints</th>
                  </tr>
                </thead>
                <tbody>
                  {([["Heat", 2, 6], ["Pests", 0, 2], ["Mold & water", 0, 2]] as const).map(([k, v, r]) => (
                    <tr key={k} className="border-t">
                      <td className="py-2">{k}</td>
                      <td className="py-2 text-right">{v}</td>
                      <td className="py-2 text-right">{r}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Row>
            <Row title="Who really owns it" text="Landlords often hold each building in its own LLC. Owners that share a tax-bill mailing address are linked, so you see the whole portfolio. Private individuals are never named.">
              <p className="max-w-[46ch] text-[17px] leading-relaxed">
                <b>Example Holdings LLC</b> is linked to 23 Boston buildings under 6 company names. Their buildings
                have more recent issues than 81% of comparable ones.
              </p>
            </Row>
            <Row title="Questions for the tour" text="Written from the evidence, so you know what to ask and why.">
              <ol className="max-w-[52ch] list-decimal space-y-3 pl-5 text-[16px] marker:text-muted-foreground">
                <li>
                  How is the unit heated, and what was fixed after the heat complaints?
                  <span className="block text-[13px] text-muted-foreground">8 heat-related records, in 2 different winters.</span>
                </li>
                <li>
                  Who manages the building day to day?
                  <span className="block text-[13px] text-muted-foreground">The owner uses 4 different company names.</span>
                </li>
              </ol>
            </Row>
          </div>
          <p className="mt-3 text-[13px] text-muted-foreground">The names and figures above are made up.</p>
        </div>
      </section>

      <section aria-labelledby="how" className="band border-t py-20 sm:py-28">
        <div className="measure grid grid-cols-1 gap-10 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
          <div>
            <h2 id="how" className="max-w-[20ch] text-4xl leading-tight sm:text-5xl">
              Rebuilt from public records every night.
            </h2>
            <p className="mt-3 max-w-[52ch] text-muted-foreground">
              A pipeline downloads four city datasets, matches 98.9% of violations and 98% of housing complaints to a
              building, links owners that share a mailing address, and runs dozens of data checks. Nothing reaches this
              site unless every check passes.
            </p>
            <a
              href="https://sanya-sajin.github.io/LeaseLens/"
              className="lift mt-7 inline-flex h-11 items-center rounded-xl border bg-card px-5 font-medium"
            >
              See last night&apos;s build
            </a>
          </div>
          <dl className="grid grid-cols-1 gap-x-10 gap-y-6 self-center sm:grid-cols-2">
            {[
              ["Property assessment", "who owns each parcel"],
              ["Street addresses", "the city's official list"],
              ["Code violations", "Inspectional Services"],
              ["311 requests", "heat, pests, mold, more"],
            ].map(([k, v]) => (
              <div key={k}>
                <dt className="font-heading text-xl">{k}</dt>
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

function Row({ title, text, children }: { title: string; text: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-1 gap-5 py-8 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] md:gap-12">
      <div>
        <h3 className="font-heading text-2xl">{title}</h3>
        <p className="mt-1.5 max-w-[42ch] text-[15px] text-muted-foreground">{text}</p>
      </div>
      <div className="md:pt-1">{children}</div>
    </div>
  );
}
