# LeaseLens, end to end: a deep dive

This is the one document to study if you want to explain any part of LeaseLens with confidence. It covers what the project does and how each piece works. It also gives the reason behind each choice, what went wrong along the way, and the questions you're likely to get, with answers.

The other docs go deeper on one thing each: [`guide.md`](guide.md) (the hub, with the build log), [`how_it_works.md`](how_it_works.md) (file by file), [`decisions.md`](decisions.md) (full reasoning), [`site_design.md`](site_design.md) (the website's design) and [`data_sources.md`](data_sources.md) (the city's datasets).

---

## 1. The 60-second version

> When my friends and I started looking for an apartment, I realized everything I wanted to know about a building is public: code violations, 311 complaints, who owns it. But it's spread across four city datasets that don't share a key. LeaseLens joins them. It downloads the data every night, matches about 99% of violations and 98% of housing complaints to the right building, links LLCs that share a mailing address into owner networks, and ranks each building against buildings of the same type. Nothing gets published unless every data test passes. The data then goes into a Postgres database behind a read-only login, and a Next.js site reads from it, so you can paste a listing and get the building's file.

Three ideas carry most of the project:
1. **Entity resolution.** Typed-in addresses become buildings, and owner names become landlords.
2. **A quality gate.** Tested data is the only data that ever reaches users.
3. **Honesty and privacy by design.** Rankings compare like with like, caveats sit next to numbers, and private individuals are never named.

---

## 2. The system in one picture

```
 Analyze Boston (CKAN API)                          ── runs nightly in GitHub Actions, 09:00 UTC ──
   │ 1. ingest     Python: find files, skip unchanged, save every column as TEXT in Parquet
   │ 2. check      every file has the columns the models need (schema contract)
   ▼
 data/raw/*.parquet
   │ 3. build      dbt + DuckDB: staging → address matching → owner networks → marts
   │               + 25 data tests (any failure stops everything after this point)
   ▼
 warehouse.duckdb ──export──▶ app.duckdb (just the marts, ~40 MB)
   │ 4. publish    COPY into Postgres schema app_next → check → swap with app in ONE transaction
   ▼                → re-grant read access to web_reader → log the run in meta.load_runs
 Postgres on Supabase (schema app)
   │ 5. site       status page + dbt docs → GitHub Pages
   ▼
 Next.js site (web/) ── logs in as web_reader (read-only) ── server-rendered, cached 1 hour
```

| Where | What runs there | Why there |
|---|---|---|
| Your laptop | everything, on fake or real data (`make sample`, `make all`) | fast feedback |
| GitHub Actions: CI | every push: fake data → full pipeline → throwaway Postgres → every test → build the site → smoke-test it | proves the code works from a clean machine |
| GitHub Actions: nightly | the real pipeline, then publish, then the status page | keeps data fresh without a laptop |
| Supabase | Postgres 17 (free tier, AWS us-west-2) | many small, concurrent reads for the website |
| GitHub Pages | status page + dbt docs | free static hosting |
| Vercel *(next)* | the Next.js site, functions in `pdx1` (Portland) | next to the database; a preview link per PR |

---

## 3. Follow one record from start to finish

A tenant calls 311: *"No heat at 45 hemenway street apt 3"*.

1. **The city publishes it** in the 311 dataset on Analyze Boston, with a free-text address, a request type ("Heat - Excessive Insufficient"), dates and a status.
2. **Ingest** (`ingest/__main__.py`) asks the CKAN API which files the dataset has (`package_show`), picks them using rules in `config/sources.yml`, downloads them, and stores every column as **text** in Parquet. If the file hasn't changed since last time (checked against `_manifest.json`), it's skipped.
3. **Check** (`make check`) confirms the file still has every column we use. This is how we caught four column renames on the first real run.
4. **Staging** (`stg_service_requests.sql`) casts types with `try_cast` (bad values become NULL instead of crashing) and cleans the address. `norm_street('hemenway street')` gives `HEMENWAY ST`. `categorize()` turns the request type into the category `heat`, using regex rules in `vars.categories`.
5. **Matching** (`int_service_requests_matched.sql`, via the `match_to_lot()` macro) tries, most reliable first:
   1. the city's own address ID, if present;
   2. number + street + ZIP, if it points to **exactly one** lot;
   3. if it points to several lots, the one whose own tax record carries that address (decision #10);
   4. number + street, if that street name is unique citywide.

   The record keeps its `match_method`, so match rates can be measured and tested.
6. **Marts:**
   - `mart_lots` counts the record for its building. It counts toward `req_heat_recent` if it's from the last 3 years, and toward `winters_with_heat_complaints`.
   - `percent_rank()`, partitioned by building type, places the building among buildings of the same type (decision #12).
   - `mart_events` keeps the record itself for the timeline.
7. **Tests:**
   - `min_share_matching` checks that enough records matched.
   - `assert_home_address_matches_are_home` checks the tie-break rule.
   - `assert_individual_owners_not_named` checks privacy.
   - If any test fails, nothing below runs.
8. **Publish** (`scripts/load_serving_db.py`):
   - Copies the marts into Postgres schema `app_next` with `COPY`, builds indexes, and checks row counts against DuckDB.
   - Then swaps `app_next` in for `app` inside one transaction, re-grants read access, and logs the run.
9. **The website:**
   - You paste the listing. `parseAddress()` finds "45 Hemenway St, unit 3".
   - Postgres cleans the street with `app.norm_street()` (the same rules), and the `pg_trgm` index tolerates typos.
   - The building page turns the counts into a sentence: "14 issues reported in the last 3 years. 87% of Boston three-family homes have fewer. Most were about heat."

---

## 4. Each stage: how and why

### 4.1 Ingest (`ingest/`, `config/sources.yml`)
- **How:**
  - CKAN's `package_show` lists a dataset's files. `pick_resources()` applies rules such as "CSV files whose name has FY####, newest one only".
  - Files are streamed to disk, converted to Parquet, and recorded in a manifest with their `last_modified`.
- **Why the API instead of hard-coded URLs:** the city renames files every year. The API is the stable contract.
- **Why all text** (decision #3): city CSVs have ZIP codes that lost their leading zero, blank dates and mixed formats. Typing in SQL makes each conversion visible and testable, and a bad value becomes NULL instead of crashing the download.
- **Idempotence:** running ingest twice does the same as running it once. Unchanged files are skipped.
- **A quirk we hit:** the portal left the file `name` empty and put the title in `name_translated`. `resource_name()` falls back to it.

### 4.2 Schema contract (`make check`)
`expected_columns` in `sources.yml` lists every column the models use. `make check` compares it with each downloaded file and fails if any is missing. On the first real run it found four mismatches:
- the assessment file never downloaded (the `name_translated` quirk);
- `type` → `_type` and `owner` → `_owner`: DuckDB prefixes SQL reserved words with `_`;
- `parcel` → `parcel_id`.

**Lesson:** documentation lies; data doesn't.

### 4.3 dbt + DuckDB (`transform/`)
- **DuckDB** is an analytical database that runs inside the Python process and stores everything in one file (decision #1). It's very fast for scans and joins over millions of rows, and needs no server.
- **dbt** turns a folder of `select` statements into a pipeline (decision #2):
  - `ref()` declares dependencies, so dbt knows the order and draws the lineage graph.
  - Models are views (staging) or tables (later layers).
  - Tests are queries that return the rows that break a rule. Zero rows means pass.
- **Layers:** *staging* (one view per source: types, cleanup), *intermediate* (address index and keys, matched records, owner networks), *marts* (the tables the app reads).
- **Shared functions** (`macros/udfs.sql`): `norm_street`, `zip5`, `norm_owner`, `categorize`, `display_owner` and others are DuckDB macros created when the build starts, so every model and the app call the same code (decision #4).
- **Tunable rules are dbt vars** in `dbt_project.yml`: street suffixes, owner-name noise words, entity markers, public-owner markers, categories, building types, thresholds. Changing behavior means editing a list, not code.

### 4.4 Address matching: entity resolution, part 1
- **The unit is the "lot"** (decision #5). Condo units are separate parcels, but they share a lot (`gis_id`), and renters care about the building.
- `int_address_index` stacks every known address (the city's official SAM list, plus the tax records) with its lot. `int_address_keys` builds lookup keys and counts how many lots each key points to.
- **Ambiguity is the core problem.** Boston repeats street names across neighborhoods, and one address can sit on a building plus a side lot. A key that points to 2+ lots is not used; it's never a guess.
- **Decision #10** measured three tie-break rules on real data before choosing one. Rule B (use the lot whose own tax record carries the address) rescued exactly the 3,395 complaints predicted. Housing 311 matching went from 96.6% to 98.0%, guarded by a data test and a planted case in the sample data.

### 4.5 Owner networks: entity resolution, part 2 (`int_owner_networks.py`)
- **Nodes:**
  - Companies and trusts are identified by normalized name (`norm_owner` strips LLC, INC, TRUST…).
  - People are identified by name plus mailing address, because common names collide.
- **Edges:** owners that share a tax-bill mailing address.
- **Union-find** (disjoint sets) merges connected owners into networks. It's the classic algorithm for connected components, nearly linear time.
- **Hubs** (decision #6): an address shared by more than 60 owners is a law firm, bank or management company, not one landlord. It isn't used as a link, or strangers would merge into one blob.
- **Known misses:** a landlord who uses a different mailing address per LLC. The fix is the state corporations registry, which has no bulk download.

### 4.6 Ranking (decisions #8 → #12)
- **The first plan** (decision #8) was recent issues per unit, as a percentile citywide.
- **The data said no.** The FY2026 tax file (and FY2025, checked) has unit counts only for condo buildings, so 87,342 houses and apartment buildings couldn't be ranked.
- **The fix** (decision #12): rank each building only against buildings of the same type. Building type comes from the land-use code: single-, two-, three-family, apartments 4-6 and 7+, subsidized, public housing, mixed-use, and condo.
  - `percent_rank() over (partition by building_type order by recent_issues)`; condo buildings are compared per unit.
  - Types with fewer than 10 buildings aren't ranked.
  - A landlord's score is the average of its buildings' percentiles.
- **Result:** 78,797 buildings ranked, up from 10,906. 3,463 landlords ranked, up from 0.
- **Honest limits:**
  - 311 volume partly reflects who complains, not just conditions.
  - "Apartment building (7+ units)" mixes 7 and 300 units.
  - That's why the site always shows the underlying records, and phrases the result as "87% of Boston three-family homes have fewer", never as a grade.

### 4.7 Privacy (decision #11)
- **The rule:** show an owner's name only if it contains a company, business-trust or institution word (LLC, INC, REALTY, NOMINEE, CONDOMINIUM, UNIVERSITY, AUTHORITY, CITY OF…) **and** no personal-trust word (REVOCABLE, FAMILY, LIVING…). Everyone else is "Individual owner".
- **Applied in the marts**, so private names never reach Postgres or the website. Networks list only public names, count the private ones, and show shared mailing addresses only if the network includes a company (a person's tax-bill address is usually their home).
- **Enforced by a test:** `assert_individual_owners_not_named` fails the build if any app table would show a non-public name.
- **Trade-off:** it errs toward hiding. "PIZZUTI FAMILY INC" is hidden. Tune the lists if needed.
- **Result:** 36,652 of 173,413 parcels show a name.

### 4.8 Serving layer (`scripts/load_serving_db.py`, decision #9)
- **Why a second database:**
  - DuckDB is built for big scans with one writer.
  - A website needs the opposite: many small, concurrent lookups ("this one building").
  - Postgres is built for that. This "warehouse → serving database" split is how data teams ship data products.
- **Blue/green swap:**
  - Load everything into `app_next` with `COPY` (bulk load, far faster than inserts).
  - Build indexes, including a **trigram GIN index** on street names for typo-tolerant search.
  - Check row counts against DuckDB, plus a minimum of 50,000 buildings.
  - Then, inside **one transaction**, rename `app` → `app_old`, `app_next` → `app`, and drop the old one. Readers see yesterday's data or today's, never half of each. A failed load changes nothing.
- **Also published:**
  - `app.norm_street()`: generated from the same suffix list as the DuckDB macro, with a test that both engines agree on tricky inputs.
  - `meta.load_runs`: one row per load (when, which commit, row counts, seconds).

### 4.9 Security
- **Secrets:**
  - The nightly's database URL is a GitHub secret. Locally it lives in `.env` / `web/.env.local`, which git ignores.
  - Supabase's direct connection is IPv6-only and fails from GitHub runners, so the nightly uses the **session pooler**. The website uses the **transaction pooler**.
- **The incident:**
  - What happened: the password contained `@`, which broke URL parsing, and the driver's error message printed part of the password into a public CI log.
  - The response: rotate the password, delete the log, percent-encode passwords automatically, and never print driver errors.
  - The lesson: treat error text like data you don't control.
- **Least privilege:**
  - The website logs in as `web_reader`, which:
    - can only `select` from `app` and `meta.load_runs`;
    - runs in read-only transactions by default;
    - has a 5-second statement timeout and at most 20 connections.
  - Grants belong to tables, and every load creates new tables, so the load script re-grants inside the swap transaction.
  - CI proves the role can read and search but can't delete, even after switching read-only mode off.
- **Hygiene:** no tracking, no accounts, no cookies on the site.

### 4.10 Orchestration and quality gate (`.github/workflows/`)
- **CI (every push):**
  - Generate the fake dataset, which has the same shape and quirks as the real files.
  - Build the whole pipeline and run the 25 dbt tests.
  - Publish to a throwaway Postgres 17, logged in exactly like production, then run the 28 pytest tests.
  - Build the website and smoke-test it (home page, exact search, a typo plus listing text, a building report, a 404).
- **Nightly:**
  - Ingest → check → build → export → publish → status page → deploy to Pages.
  - Each step only runs if the previous one succeeded. That *is* the quality gate: bad data stops before users see it.
- **Fake data on purpose:** CI never downloads anything, so it's fast and deterministic. The generator plants known cases (a landlord network, a house plus side lot, private owners) that the tests look for.

### 4.11 The website (`web/`, decisions #13 and #14)
- **Stack:** Next.js 16 (App Router), TypeScript, Tailwind CSS v4, shadcn/ui, and the `postgres` driver.
- **Server-side only:**
  - Pages are React server components that query Postgres and send finished HTML.
  - `db.ts` imports `server-only`, so the build fails if browser code ever touches it.
  - No database credential ever reaches a browser.
- **Pooler settings:** a serverless function opens short-lived connections, so it uses the transaction pooler. Prepared statements are off, because the pooler hands each transaction to whichever real connection is free.
- **Caching** ("Cache Components"):
  - Every query starts with `"use cache"` + `cacheLife("hours")`.
  - Pages ship a static shell instantly and stream the report in.
  - An hour is safe because the data changes nightly.
- **Search:**
  - `parseAddress()` finds the address in pasted text (a port of the Python parser, same test cases).
  - The house number must match exactly. The street can match exactly, by prefix (still typing), or by close spelling (the trigram `%` operator).
  - Results rank exact matches first, then same ZIP, then similarity.
- **Design** (decision #14, `site_design.md`):
  - Every building gets a *file*, like a property record card. The address is the title on a slate band, followed by a one-sentence verdict, peer standing and (next) the record strip: a timeline with heating seasons shaded.
  - Colors: Boston slate, brick, harbor teal. The teal/brick pair was checked with a color validator for colorblind safety and contrast in light and dark mode.
  - Type: Schibsted Grotesk and Public Sans.
- **Accessibility:**
  - The search box is a real ARIA combobox.
  - Every graphic has a text equivalent, and color is never the only signal.
  - Visible focus, reduced-motion support, and pages that work at 375px wide.

---

## 5. Every decision, and how to defend it

| # | Decision | If someone pushes back… |
|---|---|---|
| 1 | DuckDB + Parquet for the pipeline | "Why not Postgres for everything?" A few million rows, analytical scans, one writer: an in-process columnar engine is faster and free. Postgres comes in where it's strong (serving). |
| 2 | dbt for transformations | Dependency order, lineage, documentation and tests come built in, and it's the industry-standard workflow. |
| 3 | Raw layer is all text | Bad values become NULL in SQL instead of crashing ingestion, and every cast is visible and testable. |
| 4 | Address cleaning defined once | If the pipeline and the app cleaned addresses differently, searches would silently miss. (#13 extends this to Postgres, with a parity test.) |
| 5 | The lot is the unit of a building | Condo units are separate parcels; renters care about the building. Per-unit ownership is still shown when a unit is given. |
| 6 | Owner networks by shared mailing address, skipping hubs | It links one landlord's LLCs; hubs (60+ owners) would merge strangers. Known miss: different addresses per LLC. |
| 7 | Shortlist in the session *(superseded by #9)* | Kept v1 simple; replaced by a shareable Compare URL. |
| 8 | Rank by issues per unit *(revised by #12)* | Simple and explainable, but the unit counts turned out to be missing. |
| 9 | Warehouse → Postgres → Next.js on Vercel, nightly, gated | DuckDB builds, Postgres serves, and only tested data crosses over. Rejected: polished Streamlit, DuckDB in the browser, DuckDB in serverless functions. |
| 10 | Ambiguous address → the lot whose own tax record has it | Measured three options first; picked the low-risk one; +3,395 complaints; guarded by a test. |
| 11 | Name only companies and institutions | Privacy by design; private names never reach the serving database; enforced by a test. Errs toward hiding. |
| 12 | Rank against buildings of the same type | No guessed unit counts; "87% of three-family homes have fewer" is clear. Limit: size varies within a type. |
| 13 | Site reads Postgres server-side, pooler, same region, cached; `norm_street` generated for Postgres | No credentials in the browser, fast pages, one source of truth for cleanup. Trade-off: cold starts, hidden by caching. |
| 14 | Design: every building gets a file | Trustworthy-record feel, verdict first, evidence always one tap away. Rejected letter grades (false precision). |

---

## 6. What went wrong, and what it taught

| What happened | Fix | Lesson |
|---|---|---|
| 4 column mismatches between the city's docs and its files | `expected_columns` + `make check` | Documentation lies; check the data. |
| A test picked "the first building" with no `order by` and became flaky | deterministic `order by` | SQL doesn't promise row order. |
| `describe` in DuckDB returns `column_type`, not `data_type` | read `describe` rows directly | Check the actual shape of a result before parsing it. |
| First nightly couldn't reach Supabase ("Network is unreachable") | use the session pooler (IPv4) | Free-tier direct connections are IPv6-only. |
| A password with `@` broke the URL and leaked into a public log | rotate, delete the log, percent-encode, never print driver errors | Error messages can leak secrets. |
| The status page said "0 tests passed" | `dbt docs generate` overwrote `run_results.json`; copy it first | Know which commands write which files. |
| The per-unit ranking covered only condos | rank against the same building type (#12) | Check the data before designing the metric. |
| The home page overflowed on phones | grid columns `minmax(0, 1fr)` | Grid items default to their content's min width. |
| Next.js 16 rejected `export const revalidate` | `"use cache"` + `cacheLife` | Read the docs for the version you're using; APIs change. |

---

## 7. Numbers to know (real data, Dec 9, 2026)

- **4 city datasets:** 184,552 parcels, 399,239 official addresses, 17,529 violations (2009 to 2026), and ~1.36M 311 requests, 246,535 of them housing-related.
- **Match rates:** **98.9%** of violations (94.8% via the city's own address ID) and **98.0%** of housing complaints.
- **Owner networks:** 6,647 networks link 2+ differently named owners, covering 32K parcels.
- **Publicly named owners:** 36,652 of 173,413 parcels.
- **Ranked:** 78,797 buildings and 3,463 landlords.
- **Tests:**
  - Pipeline: 15 dbt models, 25 data tests and 28 pytest tests.
  - Site: 15 unit tests and 5 smoke checks.
- **Publish:** 1,083,856 rows to Postgres in ~30 seconds, nightly. A full real dbt build takes ~55 seconds.

---

## 8. Concepts, one line each

- **ELT:** load raw data first, transform inside the database; reruns don't need a re-download.
- **Idempotent:** running it twice has the same effect as once.
- **Parquet:** a compressed, column-oriented file format; about 5–10× smaller than CSV and fast to scan.
- **CKAN:** the open-source software behind data portals like Analyze Boston; its API lists a dataset's files.
- **dbt model / `ref()` / materialization:** a `select` that dbt turns into a view or table; `ref()` declares a dependency.
- **Data test:** a query that returns rule-breaking rows; zero rows means pass.
- **Macro / UDF:** a SQL function defined once and reused everywhere.
- **Entity resolution:** deciding which records describe the same real thing (an address → a building, names → a landlord).
- **Blocking key:** a simplified key (number + street + ZIP) used to find candidate matches quickly.
- **Union-find:** an algorithm that merges linked items into groups (connected components).
- **Window function:** a calculation across related rows that keeps every row (`percent_rank() over (partition by …)`).
- **Percentile rank:** the share of the peer group below this value.
- **Trigram similarity (`pg_trgm`):** compares strings by their shared 3-letter chunks, so typos still match; a GIN index makes it fast.
- **Blue/green deployment:** build the new version beside the live one, then switch over in one step.
- **Transaction:** a group of changes that all happen, or none do.
- **`COPY`:** Postgres's bulk loader.
- **Index:** a lookup structure that makes "find rows where…" fast.
- **Least privilege:** give each component only the access it needs.
- **Connection pooler:** shares a few real database connections among many short-lived clients.
- **Prepared statement:** a query the database parses once and reuses; it breaks across a transaction pooler.
- **Server component:** a React component that runs on the server and can query a database directly.
- **Cache Components / `"use cache"`:** Next.js caches a function's result by its arguments for a set lifetime.
- **ARIA combobox:** the accessible pattern for a text box with a suggestion list.
- **Design tokens:** named values (colors, fonts) defined once and used everywhere.
- **CI/CD:** automatic checks on every change (CI) and automatic deploys (CD).

---

## 9. Questions you'll be asked, with answers

**Walk me through the architecture.**
Four city datasets → Python ingestion into all-text Parquet → a schema check → dbt on DuckDB (staging, matching, owner networks, marts) with 25 data tests → a blue/green load into Postgres on Supabase → a Next.js site reading through a read-only login. It all runs nightly in GitHub Actions, and every step is gated on the one before.

**Why DuckDB *and* Postgres?**
Different jobs. DuckDB is an in-process columnar engine: perfect for big joins with one writer. Postgres is a server built for many small concurrent reads and has trigram search. Building in one and serving from the other means a bad build never touches the live site.

**How do you match an address to a building, and how do you know it's right?**
A cascade from most to least reliable: the city's address ID, then number+street+ZIP, then the tax-record tie-break, then number+street when the street name is unique. A key that points to more than one lot is never guessed. Every record keeps its match method. Data tests enforce minimum match rates and check that the tie-break lands on the right lot, and the sample data plants known cases.

**What happens if the city changes a file tomorrow?**
`make check` fails on a missing column, or a data test fails on bad values. The nightly stops before publishing, the site keeps yesterday's data, and the failed run shows up in GitHub.

**How do you link LLCs to one landlord? What are the failure modes?**
Owners sharing a tax-bill mailing address are linked, and union-find groups them. False merges come through hubs (law firms, banks), so addresses with 60+ owners are ignored. The misses are landlords who use a different address per LLC; the fix is the state corporations registry. Networks are shown as leads, not findings.

**Your ranking uses 311. Isn't that biased?**
Yes: 311 partly measures willingness to complain. Mitigations: compare only buildings of the same type, phrase the result as a share rather than a grade, show every underlying record, and state the bias next to the number. The real test is the planned model: does the score predict future violations on held-out years?

**Why rank by building type rather than per unit?**
The tax file has unit counts only for condos. Estimating units from land-use buckets ("7-30 units") would put guessed numbers into a public ranking. Ranking within a type needs no guesses and reads clearly.

**How do you handle privacy?**
Private individuals are never named. The filter runs in the warehouse, so the serving database never receives those names, and a data test fails the build if one slips through.

**How do the website and the pipeline stay consistent on address cleanup?**
The rules are a list in the dbt project. DuckDB gets them as a macro; the load script generates the Postgres function from the same list; a test checks both on tricky inputs.

**Why a read-only database login for the website?**
Least privilege. If the site's password leaks, the worst case is reading data that's already public. The role also has a statement timeout and a connection cap, so a bug can't overload the database.

**A secret leaked into a CI log. What did you do?**
Rotated it immediately and deleted the log. Fixed the cause (a special character breaking URL parsing) by encoding passwords. Stopped printing driver errors, since they can echo the connection string.

**How would this scale to 100× the data?**
Ingest incrementally by date instead of whole files. Make the big dbt models incremental. Move the warehouse to a cloud engine (MotherDuck, BigQuery or Snowflake; dbt makes the switch mostly configuration). Partition the events table in Postgres. The serving pattern stays the same.

**How do you test a data pipeline?**
At three levels: data tests (rules about the data), unit tests (parsers, question rules, the verdict sentence) and end-to-end tests (fake data with planted cases, through the whole pipeline and the website, in CI).

**What would you do next?**
Put the site live with the full building report (the record strip). Then the landlord page and Compare. Hand-check the largest owner networks. Then a model that predicts next year's violations, to test whether the ranking means anything.

---

## 10. Map of the code

```
config/sources.yml                  datasets + expected columns (the schema contract)
ingest/__main__.py                  CKAN → Parquet, change detection, `check`
transform/dbt_project.yml           every tunable rule (vars)
transform/macros/udfs.sql           shared SQL functions (cleanup, categories, privacy)
transform/macros/match_to_lot.sql   the matching cascade
transform/models/staging/           one view per source
transform/models/intermediate/      address index/keys, matched records, owner networks (Python, union-find)
transform/models/marts/             the tables the app reads (+ _marts.yml tests and docs)
transform/tests/                    singular tests (tie-break, privacy)
scripts/make_sample_data.py         the fake city, with planted cases
scripts/load_serving_db.py          Postgres publish: COPY, indexes, checks, swap, grants, norm_street
scripts/build_site.py + pages/      the status page
sql/web_reader.sql                  the website's read-only login
web/                                the website (see web/README.md)
.github/workflows/ci.yml            every push
.github/workflows/nightly.yml       the real pipeline, nightly
tests/                              pytest: parsers, pipeline end to end, serving database
docs/                               you are here
```
