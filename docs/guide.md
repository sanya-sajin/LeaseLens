# LeaseLens: start here

This is the hub for everything about the project: what it is, how it fits together, every decision at a glance, what happened in each work session, and what you should be able to explain in an interview. It's updated at the end of every work session.

**Which doc for what:**

| Doc | Read it when you want to… |
|---|---|
| **`docs/guide.md`** (this file) | get the whole picture, review before an interview, see what happened when |
| [`docs/how_it_works.md`](how_it_works.md) | follow one record from the city's website to the screen, file by file |
| [`docs/decisions.md`](decisions.md) | know *why* something is the way it is (full reasoning and trade-offs) |
| [`docs/data_sources.md`](data_sources.md) | know what each city dataset contains, its quirks, and its caveats |
| [`docs/site_design.md`](site_design.md) | see how the website should look and behave, and why |
| [`docs/deep_dive.md`](deep_dive.md) | study the whole project end to end, with the questions you'll be asked |

---

## 1. The pitch (say this out loud until it's easy)

> Renters in Boston can't easily see a building's history. Code violations, 311 complaints and ownership records are all public, but they're spread across separate city datasets that don't share a clean key. LeaseLens joins them: you paste an address, and you get the building's violation and complaint record, ranked against similar buildings, plus who really owns it. Landlords often hide behind one LLC per building, so I link LLCs into owner networks through shared tax-bill mailing addresses. It runs as a nightly pipeline in Python, DuckDB and dbt, with data-quality tests that gate what reaches the website.

The hard part, and the interesting part, is **joining data that wasn't designed to be joined**: messy typed-in addresses on one side, parcel IDs on the other. That's *entity resolution*, a core data engineering problem.

---

## 2. The system on one page

**Today** (runs every night in GitHub Actions, on real data):

```
Analyze Boston (CKAN API)
   │  make ingest                downloads 4 datasets, skips unchanged files, stores all-text Parquet
   │  make check                 every file has the columns the models expect
   ▼
data/raw/*.parquet
   │  make build (dbt + DuckDB)  staging → address matching → owner networks → marts, + 24 data tests
   ▼
data/warehouse.duckdb ──export──▶ data/app.duckdb
   │  make publish               COPY into Postgres side schema `app_next`, check, swap in for `app` atomically
   ▼
Postgres on Supabase  ──read-only login──▶  Next.js site (web/, going live on Vercel next)
   │  make site                  status page + dbt docs ──▶ GitHub Pages (sanya-sajin.github.io/LeaseLens)
```

If any step fails, the later ones don't run: the database and the status page keep the last good data. The Streamlit prototype (`make app`) still runs locally from `data/app.duckdb`.

| Layer | Tool | One-line job |
|---|---|---|
| Ingest | Python + CKAN API | Find the right files, download them, store them as Parquet |
| Transform | dbt + DuckDB | Clean, match addresses to buildings, link owners, aggregate |
| Quality | dbt tests + pytest + CI | Prove the data and code are right on every change |
| Serving | Postgres on Supabase | Answer the website's many small queries fast |
| Site | Next.js + TypeScript on Vercel *(foundation built)* | Search, building report, landlord page, compare |
| Orchestration | GitHub Actions | CI on every push; nightly pipeline with a quality gate |
| Public page | GitHub Pages | Live pipeline status + dbt docs, rebuilt nightly |

---

## 3. Key numbers (real data)

Update these whenever they change. Interviewers love specific numbers.

| What | Value | As of |
|---|---|---|
| City datasets joined | 4 (property assessment, SAM addresses, violations, 311) | Dec 9, 2026 |
| Parcels (FY2026 assessment) | 184,552 | Dec 9, 2026 |
| Official addresses (SAM) | 399,239 | Dec 9, 2026 |
| Violations | 17,529 (2009 to Dec 2026) | Dec 9, 2026 |
| 311 requests downloaded / housing-related | ~1.36M / 246,535 (2022 to Nov 2026) | Dec 9, 2026 |
| Violations matched to a building | **98.9%** (94.8% via the city's own address ID) | Dec 9, 2026 |
| Housing 311 requests matched | **98.0%** (was 96.6% before decision #10) | Dec 9, 2026 |
| Full real build | 15 models + 25 data tests, ~55 s | Dec 9, 2026 |
| Python tests / site unit tests / site smoke checks | 28 / 15 / 5 | Dec 9, 2026 |
| Parcels whose owner is named (companies, institutions) | 36,652 of 173,413 | Dec 9, 2026 |
| Buildings ranked against their type / landlords ranked | 78,797 / 3,463 | Dec 9, 2026 |
| Rows published to Postgres nightly | 1,083,856 in ~30 s | Dec 9, 2026 |
| App database | 39.6 MB | Dec 9, 2026 |
| Live site | lease-lens-six.vercel.app, functions in pdx1 (Oregon), next to the database | Dec 9, 2026 |

---

## 4. Decisions at a glance

Full reasoning is in [`decisions.md`](decisions.md). Here's the one-liner for each:

| # | Decision | Why, in one line |
|---|---|---|
| 1 | DuckDB + Parquet, not Postgres, for the pipeline | A few million rows, read-heavy, one developer: an in-process database is fast and free |
| 2 | dbt for transformations | Dependency order, lineage and tests for free; the industry-standard workflow |
| 3 | Raw layer is all text | Bad values become NULL in SQL instead of crashing the download; every cast is visible |
| 4 | Address cleaning defined once, in SQL | If the pipeline and the app cleaned addresses differently, searches would silently miss |
| 5 | The "lot" is the unit of a building | Condo units are separate parcels; renters care about the building |
| 6 | Owner networks via shared mailing address, ignoring "hubs" | Links one landlord's LLCs; addresses with 60+ owners (law firms, banks) would merge strangers |
| 7 | Shortlist in the session *(superseded by #9)* | Kept the first version simple |
| 8 | Rank by issues per unit, as a percentile | Simple and explainable; a known bias is that 311 reflects willingness to complain |
| 9 | Next.js on Vercel, served from Postgres, nightly pipeline with a quality gate | Polished, phone-friendly, always fresh; mirrors the warehouse → serving split real teams use |
| 10 | Ambiguous address → pick the lot whose own tax record has that address | Uses the city's own records to break ties; +3,395 complaints matched, low risk |
| 11 | Name only companies, business trusts and institutions; others are "Individual owner" | Privacy by design: private names never reach the serving database, but owners' track records still show |
| 12 | Rank each building against buildings of the same type | The tax file has no unit counts outside condos; "vs. other three-family homes" needs no guessing and is easy to explain |
| 13 | The site queries Postgres server-side only, through the transaction pooler, in the same region; `norm_street()` is generated for Postgres from the same dbt list | No credentials in the browser, fast pages, and address cleanup still has one source of truth |
| 14 | Design: every building gets a "file" (address as title, verdict sentence, record strip, peer standing) | Feels like a trustworthy public record; answers "should I worry?" in five seconds |

**Open decisions:**
- None right now.

---

## 5. Concepts you should be able to explain

Each one points to where it lives in the code. Tick them off as you get comfortable.

**Data engineering**
- [ ] **ETL/ELT, and why we load raw first, then transform** (ELT): `ingest/`, then `transform/`
- [ ] **Idempotence and change detection:** re-running ingest skips unchanged files (`data/raw/_manifest.json`)
- [ ] **Parquet:** a columnar, compressed file format. Why it's ~5–10× smaller than CSV and fast to scan
- [ ] **CKAN API:** how the downloader discovers files (`package_show`) instead of hard-coding URLs
- [ ] **dbt models, `ref()`, `source()`, materializations (view vs. table):** `transform/models/`
- [ ] **dbt tests** (generic and singular), and why a test is "a query that returns the bad rows"
- [ ] **Staging → intermediate → marts layering:** one clear job per layer
- [ ] **Schema drift:** what broke on the first real run and how `make check` catches it (see the build log for Dec 9)
- [ ] **Data quality gate:** only publish when every check passes: `.github/workflows/nightly.yml`
- [ ] **Serving layer:** why the website reads from Postgres, not the warehouse; blue/green schema swap in one transaction: `scripts/load_serving_db.py`
- [ ] **Least privilege:** the website gets its own read-only database login, so a leaked password can't change anything; grants belong to tables, so they're repeated after every rebuild: `sql/web_reader.sql`
- [ ] **Indexes and `EXPLAIN`:** why a lookup by `lot_id` is instant, and what a trigram (`pg_trgm`) index does for typos
- [ ] **Secrets:** why the database URL lives in a GitHub secret / git-ignored `.env`, never in code or logs; generate passwords (`openssl rand -hex`) so they're URL-safe and never typed, and treat error messages as possible leaks
- [ ] **CI/CD:** GitHub Actions runs the whole pipeline on fake data for every push

**Data science / algorithms**
- [ ] **Entity resolution:** address → building, and owner → landlord network
- [ ] **Normalization:** `norm_street()`, `norm_owner()` in `transform/macros/udfs.sql`
- [ ] **Blocking keys and ambiguity:** why a key that points to 2+ lots is skipped, and how decision #10 breaks ties safely
- [ ] **Union-find (connected components):** `int_owner_networks.py`
- [ ] **Hub removal / thresholds:** `max_owners_per_mailing_address`, and how you'd tune it
- [ ] **Window functions:** `percent_rank()` for the building percentile
- [ ] **Fuzzy matching:** trigram / edit distance for typos ("Hemmenway")
- [ ] **Measurement bias:** why 311 counts aren't a pure measure of building condition
- [ ] **Testing a matching rule:** measure the effect on real data, guard it with a data test, and plant a known case in the sample data
- [ ] **Privacy by design:** filter private names in the marts, so the serving database never receives them, and fail the build if one slips through (decision #11)
- [ ] **Partitioned window functions:** `percent_rank() over (partition by building_type ...)` ranks within peer groups (decision #12)

**Web**
- [ ] **Server components:** the page queries the database on the server and sends finished HTML (`web/src/app/`)
- [ ] **Caching:** `"use cache"` + `cacheLife("hours")`, and why an hour is safe for data that changes nightly (`web/src/lib/queries.ts`)
- [ ] **Connection pooling:** why serverless functions use the transaction pooler, and why prepared statements must be off (`web/src/lib/db.ts`)
- [ ] **One rule, two engines:** `norm_street()` generated for Postgres from the dbt list, with a parity test (decision #13)
- [ ] **Accessibility:** an ARIA combobox, text equivalents for every graphic, color never the only signal (`web/src/components/search-box.tsx`)
- [ ] **Design tokens:** one definition per color, light and dark (`web/src/app/globals.css`)
- [ ] **Streaming and status codes:** why a streamed page can't turn into a 404 afterwards, and what Next.js does instead
- [ ] **Environment variables per deployment:** Vercel copies a value when you add it and bakes it into the next build; change it, then redeploy (`vercel env add --force`, `vercel redeploy`)
- [ ] **Edge vs. function region:** `x-vercel-id: iad1::pdx1` means the request entered near the user and ran next to the database

---

## 6. Build log

Newest at the bottom. Each entry: what we did, what went wrong, what you learned.

### Dec 7, 2026: initial build (synthetic data)
- Built the whole pipeline, app and docs against a **fake dataset** shaped like the city's files, so everything could be tested before touching real data.
- CI runs the full pipeline and tests on every push.

### Dec 9, 2026: first real run, and the plan for the website
**Did:**
- Downloaded the real data and ran `make check`, which found **4 mismatches** between the documented and live files:
  1. Property assessment never downloaded. The portal's API left the file `name` empty and kept the title in `name_translated`, so our "FY####" filter matched nothing. Fix: fall back to that field (`resource_name()` in `ingest/__main__.py`).
  2. & 3. `type` → `_type` and `owner` → `_owner`. DuckDB's `normalize_names` option prefixes SQL reserved words with an underscore.
  4. `parcel` → `parcel_id` in the address file.
- Ran `make build` on real data: 38/38 pass, and match rates already beat the 95% target (violations 98.7%, housing 311 96.6%).
- Diagnosed the remaining unmatched 311 requests. Most (6,555) are addresses that sit on two lots in the same zip, e.g. a house and the empty lot next to it. Measured three tie-break rules (decision pending).
- Found that 2025 and 2026 311 data is already in the main dataset, so roadmap task 3 needs no new source.
- Stepped back and designed the product: **decision #9** (Next.js + Supabase + Vercel, nightly pipeline with a quality gate).
- Set up GitHub tooling (`gh`) and opened the first pull request ([#1](https://github.com/sanya-sajin/LeaseLens/pull/1)).

**Lessons:**
- **Documentation lies; data doesn't.** Column names written from docs were wrong in 4 places. Having `expected_columns` plus a `make check` step turned silent breakage into a clear list.
- **Measure before you tune.** Before changing the matching, we broke the failures down by cause and counted how many each fix would rescue.
- **Keep the fake data shaped like the real data.** The sample generator had to get the same column renames, or CI would test the wrong thing.

**Later the same day: matching option B (decision #10)**
- Added a tie-break for addresses that sit on several lots: use the lot whose own tax record carries the address. Rescued exactly the 3,395 requests measured beforehand: housing 311 matching went from 96.6% to 98.0%, violations from 98.7% to 98.9%.
- Guarded it three ways: a data test (every such match lands on a lot with that address), a planted house + side lot in the sample data, and an end-to-end pytest.
- A planted record exposed a **flaky old test** that picked "the first building" with no `order by`. Fixed it to pick deterministically.
- Spot-checking the rescued matches showed some "housing" complaints are filed at non-homes (177 at a gas station). That's category tuning, still on the roadmap.
- Made the README resume-ready (CI badge, stack, highlights with real numbers).

**Lessons:**
- **Predict, then verify.** The measured estimate (3,395) matched the real result exactly, because the estimate used the same rule as the code.
- **A test without `order by` is a coin flip.** SQL doesn't promise row order unless you ask for it.

---

### Dec 9, 2026 (afternoon and evening): serving layer, privacy, ranking, the site's foundation
**Did:**
- **Serving layer** ([#4](https://github.com/sanya-sajin/LeaseLens/pull/4)): `make publish` copies the marts into Postgres on Supabase with `COPY`, builds indexes (one trigram index for typos), checks row counts, and swaps schemas in one transaction. The nightly GitHub Action runs ingest → check → build → publish → status page.
- **Live status page and README rewrite** ([#5](https://github.com/sanya-sajin/LeaseLens/pull/5)): sanya-sajin.github.io/LeaseLens shows last night's numbers and the dbt docs.
- **Incident:** a password containing `@` broke the connection string, and the driver's error printed part of it in a public CI log. Fixed by percent-encoding the password, never printing driver errors, rotating the password and deleting the log.
- **Decision #11** ([#6](https://github.com/sanya-sajin/LeaseLens/pull/6)): only companies and institutions are named; private names never leave the warehouse.
- **Decision #12** ([#7](https://github.com/sanya-sajin/LeaseLens/pull/7)): the tax file has unit counts only for condos (checked FY2025 too), so buildings are ranked against their own type. Ranked buildings went from 10,906 to 78,797.
- **Read-only login** ([#8](https://github.com/sanya-sajin/LeaseLens/pull/8)): `web_reader`, re-granted after every nightly swap; CI proves it can read but not write.
- **The site's foundation:** design plan (`site_design.md`, decision #14), Next.js app in `web/`, design tokens, typo-tolerant search, first building report, CI smoke tests (decision #13).

**Lessons:**
- **Error messages can leak secrets.** Treat a driver's error text like data you don't control.
- **Grants belong to tables.** If you rebuild tables, you have to re-grant, or the next load locks the website out.
- **Check the data before designing the metric.** "Per unit" sounded right until the unit column turned out to be empty for 87% of buildings.
- **Privacy is easiest at the source.** Filtering before the serving layer means the website can't leak what it never receives.

### Dec 9, 2026 (late): design review
**Did:**
- Checked the site against a list of common template habits and fixed three: middle-dot fact strings, an arrow on the search button, and a row of identical cards (now a spec-sheet layout). Logged in `site_design.md` §7 ([#10](https://github.com/sanya-sajin/LeaseLens/pull/10)).
- CI caught that an unknown building returned status 200: once a page starts streaming, its status is already sent, so Next.js shows the not-found page with a `noindex` tag instead. The smoke test now accepts either.

**Lessons:**
- **Streaming has a cost:** a page that streams can't change its HTTP status afterwards.
- **Generic beats nothing, specific beats generic:** a design looks expensive when its choices come from the subject (Boston slate and brick, a record card), not from a default kit.

### Dec 9, 2026 (night): the site goes on Vercel
**Did:**
- Installed the Vercel CLI, installed Vercel's GitHub app for this repo only, and imported the repo (Root Directory `web`). The site deploys from `main` and every PR gets a preview link: https://lease-lens-six.vercel.app.
- Set the website's database login (`web_reader`, transaction pooler) in `web/.env.local` and in Vercel, then proved it reads all 6 `app` tables and that writes are refused (`25006`, read-only transaction).
- Linked `web/` to the Vercel project and copied the env var with the CLI, straight from the file, so the password was never typed or shown.
- Live search still returned 503. The logs showed why: `app.norm_street()` doesn't exist yet, because the last nightly publish ran on PR #8's code, two hours before PR #9 (which creates the function) merged. A manual nightly run (4m32s, 1,083,856 rows) published it, and search, typo search and building pages now return 200.

**What went wrong:**
- A password with `@` in it broke the connection URL (`ERR_INVALID_URL`), and a line break split the `.env.local` line in two.
- The first connection test printed part of the URL in an error it didn't catch. Fixed the test (catch everything, print only the error code); the password was then replaced.
- The password was pasted into chat once, so it was replaced again.
- A correct new password was rejected for about two minutes: Supabase's pooler seems to keep the old password for a short while after `alter role` (it worked two minutes later with no change).
- Vercel kept the old value after the file was fixed: Vercel copies an env var when you add it, and only uses it in a new deployment.

**Lessons:**
- **Generate secrets, don't type them.** `openssl rand -hex 24` gives a password with only URL-safe characters; one command writes the file and puts the matching SQL on the clipboard, so it's never on screen.
- **One source of truth for a secret.** The real password lives in the database; `.env.local` and Vercel are copies. Fill the copies from the file with a pipe, not by hand.
- **Read the logs before guessing.** After the password was fixed, the 503 still looked like a password problem; one line in `vercel logs` named the real one.
- **Code and data ship separately.** Merging site code doesn't change the database; the next publish does. A deploy can be ahead of the data it needs.
- **Env var changes need a redeploy,** and password changes can take a minute to reach a connection pooler.

## 7. Interview prep

Questions you should be able to answer from this project. Draft your own answer, then check it against the docs.

1. Walk me through the architecture. Why DuckDB *and* Postgres?
2. How do you match a typed address to a building? What's your match rate, and how do you know the matches are right?
3. What happens when the city changes a file's columns? *(the Dec 9 story)*
4. How do you link LLCs to the same landlord? What are the failure modes? *(false merges through hubs; misses when a landlord uses different addresses)*
5. How do you test data, as opposed to code?
6. How would you know if tomorrow's data is bad before users see it? *(quality gate)*
7. Your ranking uses 311 complaints. What's the bias, and how would you check whether the score means anything? *(violation-prediction model)*
8. What would you do differently at 100× the data?
9. Why does the website read Postgres and not the warehouse? Why a separate read-only login? *(decisions #9, #13)*
10. How do you stop the website and the pipeline from cleaning addresses differently? *(generated function + parity test)*
11. How did you decide which owner names to show? What does the rule get wrong? *(decision #11)*
12. A secret leaked into a CI log. What did you do? *(rotate, delete, fix the cause, never print driver errors)*
