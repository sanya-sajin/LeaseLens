import Link from "next/link";

/** The mark: a house in a brick square (same as the status page). */
export function Mark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={className}>
      <rect width="32" height="32" rx="7" fill="var(--brick)" />
      <path d="M8 25V14l8-6 8 6v11h-5v-6h-6v6z" fill="#fff" />
    </svg>
  );
}

const STATUS_URL = "https://sanya-sajin.github.io/LeaseLens/";
const REPO_URL = "https://github.com/sanya-sajin/LeaseLens";

/** Top bar, drawn on the slate band of whatever page it's on. */
export function SiteHeader() {
  return (
    <header className="band">
      <div className="measure flex h-16 items-center justify-between gap-6">
        <Link href="/" className="flex items-center gap-2.5 font-heading text-[17px] font-semibold tracking-tight text-slate-foreground">
          <Mark />
          LeaseLens
        </Link>
        <nav aria-label="Site" className="flex items-center gap-6 text-[15px] text-slate-muted">
          <a href={STATUS_URL} className="hover:text-slate-foreground">How it&apos;s built</a>
          <a href={REPO_URL} className="hidden hover:text-slate-foreground sm:inline">GitHub</a>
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
            Data from <a className="underline underline-offset-4" href="https://data.boston.gov">Analyze Boston</a>,
            the City of Boston&apos;s open data portal (public domain), rebuilt every night. LeaseLens isn&apos;t
            affiliated with the City of Boston. Owner networks are inferred from public records: treat them as leads.
          </p>
          <p>No record doesn&apos;t mean no problem. Many issues are never reported.</p>
        </div>
        <div className="flex gap-5 sm:flex-col sm:gap-2 sm:text-right">
          <a className="hover:text-foreground" href={STATUS_URL}>Pipeline status</a>
          <a className="hover:text-foreground" href={`${STATUS_URL}dbt/`}>Data model</a>
          <a className="hover:text-foreground" href={REPO_URL}>Source code</a>
        </div>
      </div>
    </footer>
  );
}
