# Decision log

Short records of *why* things are the way they are. Newest at the bottom.
Format: context → decision → trade-off.

---

### 1. DuckDB + Parquet instead of Postgres (Dec 7, 2026)
**Context:** a few million rows (mostly 311), one developer, read-heavy analytics, needs to run on a laptop and a free host.
**Decision:** DuckDB, an in-process analytical database stored in one file, reading raw Parquet files directly.
**Trade-off:** no concurrent writers and no server. That's fine, since the app only reads. If the shortlist ever needs multi-user writes, that piece goes somewhere else (see #7).

### 2. dbt for transformations (Dec 7, 2026)
**Context:** the cleaning logic is a chain of SQL steps that depend on each other.
**Decision:** dbt with the dbt-duckdb adapter. Each step is a model, dbt works out the run order, and data tests run on every build.
**Trade-off:** one more tool to learn. In return I get documented lineage, tests, and the same workflow data teams use.

### 3. Raw layer is all text (Dec 7, 2026)
**Decision:** ingestion stores every column as VARCHAR, and staging models cast types with `try_cast`.
**Why:** city CSVs have mixed formats (ZIPs that lost their leading zero, blank dates). Typing in SQL makes every conversion visible and testable, and a bad value becomes NULL instead of crashing the download.

### 4. One address-cleaning function, used everywhere (Dec 7, 2026)
**Decision:** `norm_street()`, `zip5()` and others are defined once as DuckDB macros (`transform/macros/udfs.sql`) and stored in the database file. The app calls the same functions on user input.
**Why:** if the pipeline and the app cleaned addresses differently, searches would silently miss. One implementation removes that whole class of bug.

### 5. "Lot" as the unit of a building (Dec 7, 2026)
**Context:** in condo buildings every unit is its own parcel with its own owner.
**Decision:** reports roll up to the lot (`gis_id`, which all condo units share). Ownership is shown per unit when the user gives a unit number.
**Trade-off:** a lot with several buildings gets one combined report.

### 6. Owner networks: link by mailing address, skip "hubs" (Dec 7, 2026)
**Decision:** companies and trusts are identified by normalized name. People are identified by name plus mailing address, because common names collide. Owners sharing a mailing address (unit included) are linked. Addresses shared by more than 60 owners are treated as hubs (management companies, law firms, banks) and are not used as links.
**Trade-off:** misses landlords who use different mailing addresses for each LLC. The fix is state corporations data (LLC managers), which has no bulk download, so it's on the roadmap as an on-demand lookup. The threshold of 60 needs tuning on real data by looking at what's above and below it.

### 7. Shortlist: in-session now, Google Sheet next (Dec 7, 2026)
**Decision:** the first version keeps the shortlist in the browser session, with CSV download. Next step: a shared Google Sheet via a service account, so friends can see and edit it without logins.
**Why:** the data pipeline is the core of the project. The shortlist is a convenience layer.

### 8. Ranking by issues per unit (Dec 7, 2026)
**Decision:** buildings are ranked by (recent violations + recent housing 311 requests) ÷ residential units, using a percentile among residential buildings only.
**Trade-off:** simple and explainable, but 311 counts partly reflect how willing tenants are to complain, not just conditions. A model of future violations (roadmap) can test whether this measure actually predicts anything.

### 9. Web architecture: Next.js on Vercel, served from Postgres (Dec 9, 2026)
**Context:** the first real build works (98.7% of violations and 96.6% of housing 311 requests match a building). The goal now is a public site that looks polished, works well on a phone during a tour, and stays up to date without my laptop. Streamlit was the prototype; it can't look like more than a Streamlit app.
**Decision:**
- **Pipeline stays** DuckDB + dbt, and moves to a **nightly GitHub Action** (ingest → check → build → tests).
- **Quality gate:** the final tables are copied to **Postgres on Supabase** only if every test passes, so a bad city file can't break the live site.
- **Site:** Next.js + Tailwind + shadcn/ui in `web/`, deployed on **Vercel** (a preview link for every pull request, production from `main`).
- **Search:** a search table built in dbt (address variants included) and queried with Postgres trigram matching. Address cleaning still has one home (decision #4).
- **Shortlist:** a Compare page whose selection lives in the URL, so it can be shared in a group chat with no logins. This replaces the Google Sheet plan (decision #7).
- **Listings:** the address is pulled from the pasted URL or text. No scraping listing sites.
- Streamlit stays until the site does everything it does, then it's removed.

**Rejected:** polished Streamlit (looks generic); DuckDB in the browser (large download on a phone); querying the DuckDB file from Vercel functions (native binaries, cold starts).
**Trade-off:** two more services (Supabase, Vercel) and a second language (TypeScript). In return: a fast, shareable site, and a warehouse → serving-database split that mirrors how data teams ship data products. Supabase's free tier pauses after a week without activity; the nightly load keeps it awake.

### 10. Ambiguous addresses: break ties with the lot's own tax record (Dec 9, 2026)
**Context:** after the first real build, 6,555 housing 311 requests had an address that SAM ties to two or more lots in the same ZIP. Typically it's a building plus a side lot (empty land, parking, MBTA land) that the city files under the same address. Matching skipped them all. Options measured on real data: **A** never guess (0 rescued); **B** pick the lot whose *own* assessment record carries this exact address, if exactly one does (3,395); **C** B, then the only residential lot (4,144).
**Decision:** B. `int_address_keys.home_lot_id` holds the tie-break, and the matcher records it as `match_method = 'home_address'`.
**Why:** the tie-break uses the city's own record of which lot an address belongs to, so it's low-risk and easy to defend. C's extra 749 records come with a real chance of pinning a complaint about an empty lot on the house next door.
**Result:** housing 311 matched 96.6% → 98.0%; violations 98.7% → 98.9%. A singular test (`assert_home_address_matches_are_home`) checks that every such match really lands on a lot carrying that address, and the sample data plants a house + side lot to test it end to end.
**Trade-off:** about 2,500 ambiguous records stay unmatched (both or neither lot carries the address). Revisit with C, or with coordinates, if needed.

### 11. Owner names: show companies and institutions, never private individuals (Dec 9, 2026)
**Context:** the assessment data names every owner, including private people ("OBRIEN KATHLEEN M") and personal trusts that carry a person's name ("ANN MARIE FOSS REVOCABLE TRUST"). A public site pairing a person's name with complaint counts is a privacy problem, and landlord accountability is mostly about companies. Options: show every name; **companies and business trusts only**; no names at all.
**Decision:** show a name only if it contains a company, business-trust or institution word (`vars.public_owner_markers`: LLC, INC, REALTY, NOMINEE, CONDOMINIUM, UNIVERSITY, AUTHORITY, CITY OF…) and no personal-trust word (`vars.personal_trust_markers`: REVOCABLE, FAMILY, LIVING…). Everyone else is shown as "Individual owner". Applied in the marts (`display_owner()` in `macros/udfs.sql`), so private names never reach Postgres or the website. Owner networks show only their public names, and their shared mailing addresses only if the network includes a company or institution (a person's tax-bill address is usually their home).
**Why:** privacy by design: the serving database can't leak what it never receives. The network's *record* (buildings, units, issue rates) is still shown for individual owners, so renters still learn "this owner has 4 buildings and a poor track record".
**Result (real data):** 36,652 of 173,413 parcels show an owner name. Among non-owner-occupied rentals, the owner is named for 27–39% of 2–3 family homes and 61–87% of apartment and subsidized buildings. A singular test (`assert_individual_owners_not_named`) fails the build if any app table would show a non-public name.
**Trade-off:** errs toward hiding: some real companies are hidden ("PIZZUTI FAMILY INC", "150 SEAPORT TRUST", misspellings like "REALITY TRUST"). Tune the two lists if a hidden company matters.

### 12. Rank each building against buildings of the same type (Dec 9, 2026)
**Context:** decision #8 ranks buildings by issues per unit. But the FY2026 assessment file (and FY2025, checked) has unit counts only on condo buildings, so 87,342 houses and apartment buildings had no ranking, including most rentals people tour. Options: **A** estimate units from the land-use code (two-family = 2, "APT 7-30" = 18…), one citywide per-unit ranking; **B** rank each building only against buildings of the same type; **C** B as the headline plus A as a labeled estimate.
**Decision:** B. `vars.building_types` maps land-use descriptions to 9 types plus "Condo building"; `issue_percentile` is `percent_rank()` partitioned by `building_type`. Condo buildings are compared per unit (they have real counts), other types by recent issues per building. Types with fewer than `min_peer_group` (10) buildings aren't ranked. A landlord's score is the average of its buildings' percentiles (2+ ranked buildings).
**Why:** no guessed numbers, and "more issues than 87% of Boston three-family homes" is a sentence a renter understands immediately. A wide bucket like "7-30 units" would make A's estimates misleading.
**Result (real data):** 78,797 buildings ranked (was 10,906 condo buildings only); 3,463 landlords ranked (was 0).
**Trade-off:** within a type, size still varies ("Apartment building (7+ units)" mixes 7 and 300 units), so bigger buildings in a bucket look worse. The ranking isn't citywide across types.

### 13. How the website reads the data (Dec 9, 2026)
**Context:** the site needs typo-tolerant search and fast building pages. The data lives in Postgres (decision #9), behind a read-only login (`web_reader`).
**Decision:**
- **Server-side only.** Next.js server components and route handlers query Postgres directly with the `postgres` driver, through one module (`web/src/lib/db.ts`) that can't be imported by browser code. The browser never holds a database credential.
- **No Supabase client library or Data API.** The `app` schema isn't exposed over HTTP; one access path is easier to secure and explain.
- **Transaction pooler** (port 6543). Serverless functions open many short connections; the pooler shares a few real ones. Prepared statements are off, because the pooler can't keep them between transactions.
- **Region:** functions run in Vercel's `pdx1` (Portland), next to Supabase in AWS `us-west-2` (Oregon). Every query is a same-region round trip.
- **Caching:** building pages are cached for an hour (incremental static regeneration). The data only changes nightly.
- **Address cleanup keeps one home (extends #4).** The street-name rules stay in `dbt_project.yml`. The load script generates a Postgres `app.norm_street()` from the same list, and a test checks that DuckDB and Postgres clean a set of tricky addresses identically. Finding the address inside pasted text (a parsing step, not cleanup) is ported from `leaselens/address.py` to TypeScript, with the same test cases.
- **npm,** not pnpm: it's already installed, so there's nothing extra to set up.
**Trade-off:** server-rendered pages need a running function (not a static file), which is slower on a cold start than a CDN file; caching hides most of that. Two engines run the street-name rules, kept honest by a test rather than by construction.

### 14. Website design language (Dec 9, 2026)
**Decision:** every building gets a *file*, modeled on a property record card: the address as the title on a slate band, a one-sentence verdict, and two signature graphics. The **record strip** is a timeline of every record, one row per category, with heating seasons shaded. **Peer standing** places the building among buildings of its type. Colors: white ground, Boston slate `#1e2b37`, brick accent, harbor-teal support. Type: Schibsted Grotesk (display) and Public Sans (text). The full plan is in [`site_design.md`](site_design.md).
**Why:** the site should feel like a trustworthy public record, not a listing site or a dashboard. The verdict-first layout answers "should I worry?" in five seconds on a phone, and every number links to its evidence.
**Rejected:** the status page's cream-and-serif look (reads as a template at website scale); letter grades (they imply a precision the 311 data doesn't have, and would change what the ranking means: decision #12 stays as is, phrased in words).

### 15. Website look: "Lamplight" (Dec 10, 2026; replaces the look in #14)
**Context:** the first deployed version (white ground, slate band, Schibsted Grotesk) felt like a stock template, and I preferred the status page's warm, dark, serif look. Three dark directions were mocked up with the same example building: **A Lamplight** (the status page grown into the full site), **B Dusk** (sky gradient and brownstones at blue hour), **C Harbor night** (deep teal, aurora, product-site style).
**Decision:** A. Warm charcoal ground `#16140f` with soft ember and teal glows that drift slowly; Newsreader (serif) for headings and big numbers, Hanken Grotesk for text; ember `#e8805f` as the accent (brand, "more issues" pole), teal `#7fcfc4` for "fewer issues". Dark only: no light theme. Motion is allowed where it explains or rewards: content rises in on load, the peer marker slides to its place, the record strip draws itself, the search box has a slowly circling gradient border. Everything is visible without the motion, and `prefers-reduced-motion` turns it off.
**What stays from #14:** every building gets a file, the verdict-first layout, the record strip and peer standing, plain words, no letter grades.
**Why:** it's the look I liked, it matches the status page so the project reads as one thing, and a warm dark page is easier on the eyes at night when people browse listings.
**Trade-off:** dark-only ignores people who prefer light pages, and glows and animations cost battery and frame rate on old phones; the glows are plain gradients (no blur filters) to keep them cheap.
