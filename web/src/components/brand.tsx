import Link from "next/link";

/** The mark: a house in an ember square that glows softly (same house as the status page). */
export function Mark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={`${className} drop-shadow-[0_0_12px_rgb(232_128_95/0.45)]`}>
      <defs>
        <linearGradient id="mark-ember" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f3b27a" />
          <stop offset="0.55" stopColor="#e8805f" />
          <stop offset="1" stopColor="#b4432c" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="8" fill="url(#mark-ember)" />
      <path d="M8 25V14l8-6 8 6v11h-5v-6h-6v6z" fill="#1a120c" fillOpacity="0.85" />
    </svg>
  );
}

const STATUS_URL = "https://sanya-sajin.github.io/LeaseLens/";
const REPO_URL = "https://github.com/sanya-sajin/LeaseLens";

export function SiteHeader() {
  return (
    <header className="band">
      <div className="measure flex h-16 items-center justify-between gap-6">
        <Link href="/" className="flex items-center gap-2.5 text-[17px] font-semibold tracking-tight">
          <Mark />
          LeaseLens
        </Link>
        <nav aria-label="Site" className="flex items-center gap-7 text-[15px] text-muted-foreground">
          <a href={STATUS_URL} className="transition-colors hover:text-foreground">How it&apos;s built</a>
          <a href={REPO_URL} className="hidden transition-colors hover:text-foreground sm:inline">GitHub</a>
        </nav>
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="band border-t py-10 text-sm text-muted-foreground">
      <div className="measure grid grid-cols-1 gap-6 sm:grid-cols-[minmax(0,1fr)_auto]">
        <div className="max-w-[62ch] space-y-2">
          <p>
            Data from <a className="underline underline-offset-4 hover:text-foreground" href="https://data.boston.gov">Analyze Boston</a>,
            the City of Boston&apos;s open data portal (public domain), rebuilt every night. LeaseLens isn&apos;t
            affiliated with the City of Boston. Owner networks are inferred from public records: treat them as leads.
          </p>
          <p>No record doesn&apos;t mean no problem. Many issues are never reported.</p>
        </div>
        <div className="flex gap-5 sm:flex-col sm:gap-2 sm:text-right">
          <a className="transition-colors hover:text-foreground" href={STATUS_URL}>Pipeline status</a>
          <a className="transition-colors hover:text-foreground" href={`${STATUS_URL}dbt/`}>Data model</a>
          <a className="transition-colors hover:text-foreground" href={REPO_URL}>Source code</a>
        </div>
      </div>
    </footer>
  );
}
