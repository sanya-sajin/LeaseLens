import Link from "next/link";
import { SiteFooter, SiteHeader } from "@/components/brand";

export default function NotFound() {
  return (
    <>
      <div className="bg-slate text-slate-foreground">
        <SiteHeader />
      </div>
      <main id="main" className="band flex-1 py-16">
        <div className="measure max-w-[60ch]">
          <h1 className="text-3xl font-bold">We don&apos;t have that page.</h1>
          <p className="mt-3 text-muted-foreground">
            The link may be old, or the building may have a new record number after the city&apos;s yearly update.
          </p>
          <Link href="/" className="mt-6 inline-flex h-11 items-center rounded-lg bg-slate px-4 font-medium text-slate-foreground">
            Search for an address
          </Link>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
