// Where this building sits among Boston buildings of the same type
// (decision #12). Diverging scale: teal = fewer issues, gray = typical,
// brick = more. The marker carries a text label, so color is never the only cue.
import { cn } from "@/lib/utils";
import { peersLabel } from "@/lib/format";

export function PeerStanding({
  percentile,
  buildingType,
  peerCount,
  className,
}: {
  percentile: number;
  buildingType: string;
  peerCount?: number | null;
  className?: string;
}) {
  const pct = Math.round(percentile * 100);
  const left = Math.min(Math.max(percentile * 100, 1.5), 98.5);
  return (
    <figure className={cn("w-full", className)}>
      <figcaption className="sr-only">
        {pct}% of Boston {peersLabel(buildingType)} have fewer recent issues than this building.
      </figcaption>
      {/* A gradient bar (teal -> gray -> ember) with a glowing marker that slides
          from the middle to this building's place when the page loads. */}
      <div className="relative pt-9" aria-hidden>
        <div
          className={cn(
            "slide-in absolute top-0 whitespace-nowrap rounded-md bg-foreground px-2 py-1 text-[13px] font-semibold text-background",
            // keep the label inside the bar near either end
            left > 80 ? "-translate-x-[calc(100%-8px)]" : left < 20 ? "-translate-x-2" : "-translate-x-1/2",
          )}
          style={{ left: `${left}%` }}
        >
          This building
        </div>
        <div className="h-2 rounded-full bg-[linear-gradient(90deg,var(--fewer),var(--typical)_42%,var(--typical)_58%,var(--more))]" />
        <span
          className="slide-in absolute top-[calc(2.25rem+4px)] size-[18px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-foreground shadow-[0_0_0_4px_rgb(232_128_95/0.35),0_0_20px_var(--ember)]"
          style={{ left: `${left}%` }}
        />
      </div>
      <div className="mt-3 flex justify-between text-[13px] text-muted-foreground" aria-hidden>
        <span>Fewer issues</span>
        <span>Typical</span>
        <span>More issues</span>
      </div>
      {peerCount ? (
        <p className="mt-1 text-[13px] text-muted-foreground">
          Compared with {peerCount.toLocaleString("en-US")} {peersLabel(buildingType)}, last 3 years.
        </p>
      ) : null}
    </figure>
  );
}
