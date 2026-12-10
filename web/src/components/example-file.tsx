// The home page's picture: an example building file (decision #14), drawn
// with the same pieces as a real report. All figures are illustrative.
import { PeerStanding } from "@/components/peer-standing";

// Example records: [row, position 0..1 across Jan 2023 -> Dec 2026, is violation]
const ROWS = ["Heat", "Pests", "Mold & water"] as const;
const MARKS: [number, number, boolean][] = [
  [0, 0.04, false], [0, 0.07, true], [0, 0.09, false], [0, 0.27, false], [0, 0.29, false],
  [0, 0.31, true], [0, 0.53, false], [0, 0.56, false], [0, 0.79, false], [0, 0.81, false],
  [1, 0.42, false], [1, 0.66, false], [2, 0.18, false], [2, 0.61, true],
];
// Heating season (Sept 15 - June 15) for each winter, as 0..1 spans
const YEAR = 1 / 4;
const WINTERS = [-1, 0, 1, 2, 3].map((y) => [
  Math.max(0, (y + 0.71) * YEAR),
  Math.min(1, (y + 1.45) * YEAR),
]);

export function ExampleFile() {
  return (
    <figure
      aria-label="Example of a building report"
      // Tilted slightly toward the headline; it straightens when you point at it.
      className="panel rise p-6 shadow-[0_40px_80px_-30px_rgb(0_0_0/0.6)] transition-transform duration-700 ease-out sm:p-7 lg:[transform:perspective(1400px)_rotateY(-7deg)_rotateX(3deg)] lg:hover:[transform:perspective(1400px)_rotateY(0)_rotateX(0)]"
      style={{ "--d": 3 } as React.CSSProperties}
    >
      <p className="text-[13px] text-muted-foreground">Dorchester, three-family home built in 1905</p>
      <p className="mt-1 font-heading text-[32px] leading-tight tracking-tight">12 Example St</p>

      <p className="mt-4 text-[17px] font-semibold leading-snug">14 issues reported in the last 3 years.</p>
      <p className="text-[15px] text-muted-foreground">87% of Boston three-family homes have fewer. Most were about heat.</p>
      <PeerStanding percentile={0.87} buildingType="Three-family home" className="mt-5" />

      <div className="mt-7" aria-hidden>
        <div className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-y-2 text-[13px]">
          {ROWS.map((label, row) => (
            <div key={label} className="contents">
              <span className="self-center text-muted-foreground">{label}</span>
              <div className="relative h-6 overflow-hidden rounded-[4px] bg-muted">
                {WINTERS.map(([a, b], i) => (
                  <span
                    key={i}
                    className="absolute inset-y-0 bg-ember-light/[0.09]"
                    style={{ left: `${a * 100}%`, width: `${(b - a) * 100}%` }}
                  />
                ))}
                {MARKS.filter(([r]) => r === row).map(([, x, isViolation], i) => (
                  <span
                    key={i}
                    className={`absolute w-[3px] -translate-x-1/2 rounded-full ${isViolation ? "inset-y-0.5 bg-more shadow-[0_0_8px_var(--ember)]" : "inset-y-[7px] bg-foreground/75"}`}
                    style={{ left: `${x * 100}%` }}
                  />
                ))}
              </div>
            </div>
          ))}
          <span />
          <div className="flex justify-between text-muted-foreground tabular">
            <span>2023</span><span>2024</span><span>2025</span><span>2026</span>
          </div>
        </div>
        <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted-foreground">
          <span className="inline-flex items-center gap-1.5"><span className="h-3 w-[3px] rounded-full bg-more" />Code violation</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-2 w-[3px] rounded-full bg-foreground/70" />311 complaint</span>
          <span className="inline-flex items-center gap-1.5"><span className="h-3 w-3 rounded-[2px] bg-ember-light/[0.15]" />Heating season</span>
        </p>
      </div>
      <figcaption className="mt-5 border-t pt-3 text-[13px] text-muted-foreground">An example report. The address and figures are made up.</figcaption>
    </figure>
  );
}
