// GET /api/search?q=45+hemen  ->  { parsed, hits }
// Called by the search box as the visitor types.
import { NextResponse } from "next/server";
import { parseAddress } from "@/lib/address";
import { searchAddresses } from "@/lib/queries";

export async function GET(request: Request) {
  const q = new URL(request.url).searchParams.get("q") ?? "";
  const parsed = parseAddress(q);
  try {
    const hits = await searchAddresses(parsed);
    return NextResponse.json(
      { parsed, hits },
      // The data changes once a night, so the CDN can reuse an answer for an hour.
      { headers: { "Cache-Control": "public, s-maxage=3600, stale-while-revalidate=86400" } },
    );
  } catch (err) {
    console.error("search failed:", (err as Error).name);
    return NextResponse.json({ parsed, hits: [], error: "unavailable" }, { status: 503 });
  }
}
