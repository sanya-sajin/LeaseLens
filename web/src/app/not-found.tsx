import Link from "next/link";
import { SiteFooter, SiteHeader } from "@/components/brand";

export default function NotFound() {
  return (
    <>
      <SiteHeader />
      <main id="main" className="band flex-1 py-16">
        <div className="measure max-w-[60ch]">
          <h1 className="font-heading text-4xl sm:text-5xl">We don&apos;t have that page.</h1>
          <p className="mt-3 text-muted-foreground">
            The link may be old, or the building may have a new record number after the city&apos;s yearly update.
          </p>
          <Link href="/" className="mt-6 inline-flex h-11 items-center btn-ember rounded-xl px-5 font-semibold">
            Search for an address
          </Link>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
