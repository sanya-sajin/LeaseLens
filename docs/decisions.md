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
