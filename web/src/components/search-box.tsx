"use client";

// The search box: an ARIA combobox (https://www.w3.org/WAI/ARIA/apg/patterns/combobox/).
// Type or paste anything; suggestions appear as you type; arrow keys move,
// Enter opens, Escape closes. Without JavaScript it's still a plain form
// that submits to /search.
import { useEffect, useId, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Search, Loader2 } from "lucide-react";
import { placeLine } from "@/lib/format";
import { cn } from "@/lib/utils";
import { buildingHref } from "@/lib/links";

type Hit = {
  lot_id: string;
  address: string;
  zip5: string | null;
  neighborhood: string | null;
  building_type: string | null;
  exact: boolean;
  unit: string | null;
};

export function SearchBox({
  defaultValue = "",
  autoFocus = false,
  size = "lg",
}: {
  defaultValue?: string;
  autoFocus?: boolean;
  size?: "lg" | "md";
}) {
  const router = useRouter();
  const id = useId();
  const listId = `${id}-list`;
  const [q, setQ] = useState(defaultValue);
  const [hits, setHits] = useState<Hit[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [loading, setLoading] = useState(false);
  const [hint, setHint] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);
  const input = useRef<HTMLInputElement>(null);

  // Ask the server for suggestions, 150 ms after the visitor stops typing.
  useEffect(() => {
    const text = q.trim();
    if (text.length < 4) return; // too short to search; see `tooShort` below
    const timer = setTimeout(async () => {
      abort.current?.abort();
      const ctrl = new AbortController();
      abort.current = ctrl;
      setLoading(true);
      try {
        const res = await fetch(`/api/search?q=${encodeURIComponent(text)}`, { signal: ctrl.signal });
        const data = await res.json();
        setHits(data.hits ?? []);
        setActive(-1);
        // Only show suggestions while the visitor is in the box (not for a pre-filled query).
        setOpen(document.activeElement === input.current);
        setHint(
          data.error
            ? "Search is unavailable right now. Try again in a minute."
            : !data.parsed?.number
              ? "Start with the house number, like 45 Hemenway St."
              : (data.hits ?? []).length === 0
                ? "No Boston building at that address. Check the number and street."
                : null,
        );
      } catch (err) {
        if ((err as Error).name !== "AbortError") setHint("Search is unavailable right now.");
      } finally {
        if (!ctrl.signal.aborted) setLoading(false);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [q]);

  function go(hit: Hit) {
    setOpen(false);
    router.push(buildingHref(hit));
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown" && hits.length) {
      e.preventDefault();
      setOpen(true);
      setActive((a) => (a + 1) % hits.length);
    } else if (e.key === "ArrowUp" && hits.length) {
      e.preventDefault();
      setActive((a) => (a <= 0 ? hits.length - 1 : a - 1));
    } else if (e.key === "Escape") {
      setOpen(false);
      setActive(-1);
    } else if (e.key === "Enter" && open && active >= 0) {
      e.preventDefault();
      go(hits[active]);
    }
  }

  const tooShort = q.trim().length < 4;
  const showList = open && !tooShort && (hits.length > 0 || hint);
  const big = size === "lg";

  return (
    <form
      role="search"
      action="/search"
      className="relative w-full"
      onSubmit={(e) => {
        // A single exact match? Go straight to it. Otherwise show all results.
        const exact = hits.filter((h) => h.exact);
        if (exact.length === 1) {
          e.preventDefault();
          go(exact[0]);
        }
      }}
    >
      <label htmlFor={`${id}-input`} className="sr-only">
        Address or listing text
      </label>
      {/* The outer div draws the circling gradient border; the inner one is the field. */}
      <div className={cn("glow-border", big ? "rounded-2xl" : "rounded-xl")}>
      <div
        className={cn(
          "flex items-center gap-3 bg-[#1b1813] text-foreground",
          big ? "h-16 rounded-[14.5px] pl-5 pr-2" : "h-12 rounded-[10.5px] pl-4 pr-1.5",
        )}
      >
        <Search aria-hidden className={cn("shrink-0 text-muted-foreground", big ? "size-5" : "size-4")} />
        <input
          ref={input}
          id={`${id}-input`}
          name="q"
          type="text"
          inputMode="search"
          autoComplete="off"
          spellCheck={false}
          autoFocus={autoFocus}
          placeholder="Paste an address or a whole listing"
          className={cn(
            "min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground",
            big ? "text-lg" : "text-base",
          )}
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 120)}
          onKeyDown={onKeyDown}
          role="combobox"
          aria-expanded={Boolean(showList)}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
        />
        {loading && <Loader2 aria-hidden className="size-4 shrink-0 animate-spin text-muted-foreground" />}
        <button
          type="submit"
          className={cn(
            "btn-ember inline-flex shrink-0 items-center gap-2 rounded-[10px] font-semibold",
            big ? "h-12 px-5" : "h-9 px-3 text-sm",
          )}
        >
          Look it up
        </button>
      </div>
      </div>

      {showList && (
        <div className="absolute inset-x-0 top-full z-20 mt-2 overflow-hidden rounded-xl border bg-popover text-popover-foreground shadow-2xl shadow-black/50">
          <ul id={listId} role="listbox" aria-label="Matching buildings">
            {hits.map((hit, i) => (
              <li
                key={`${hit.lot_id}-${hit.zip5}`}
                id={`${listId}-${i}`}
                role="option"
                aria-selected={i === active}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => go(hit)}
                onMouseEnter={() => setActive(i)}
                className={cn(
                  "flex cursor-pointer items-baseline justify-between gap-4 border-b px-4 py-3 last:border-b-0",
                  i === active && "bg-accent",
                )}
              >
                <span className="min-w-0">
                  <span className="block truncate font-medium">
                    {hit.address}
                    {hit.unit && <span className="text-muted-foreground">, unit {hit.unit}</span>}
                  </span>
                  <span className="block truncate text-sm text-muted-foreground">
                    {placeLine(hit.neighborhood, hit.zip5, hit.building_type)}
                  </span>
                </span>
                {!hit.exact && <span className="shrink-0 text-xs text-muted-foreground">Closest spelling</span>}
              </li>
            ))}
          </ul>
          {hint && <p className="px-4 py-3 text-sm text-muted-foreground">{hint}</p>}
        </div>
      )}
    </form>
  );
}
