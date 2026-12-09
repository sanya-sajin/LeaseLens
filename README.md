# LeaseLens 🏠

[![ci](https://github.com/sanya-sajin/LeaseLens/actions/workflows/ci.yml/badge.svg)](https://github.com/sanya-sajin/LeaseLens/actions/workflows/ci.yml)

**A background check for Boston apartments, built from the city's public records.**

`Python` · `DuckDB` · `dbt` · `SQL` · `pytest` · `GitHub Actions` · *coming next:* `Postgres (Supabase)` · `Next.js` · `Vercel`

### Highlights (on real City of Boston data, Dec 2026)
- **ELT pipeline over 4 open datasets:** 184K parcels, 399K official addresses, 17.5K code violations, 1.36M 311 requests (2022–2026), pulled from the city's CKAN API with change detection and stored as Parquet.
- **Entity resolution, measured:** typed-in addresses are matched to buildings for **98.7% of violations** and **96.6% of housing 311 complaints**. Every record keeps *how* it was matched, so the rate is tested and tracked.
- **LLC owner networks:** owners are linked through shared tax-bill mailing addresses using union-find, with "hub" addresses (law firms, banks) excluded to avoid false merges.
- **Data quality as code:** dbt data tests, a column-drift check that caught 4 schema mismatches on the first real run, and CI that rebuilds the whole pipeline on every push.
- **Documented decisions:** every design choice and trade-off is logged in [`docs/decisions.md`](docs/decisions.md); the build log is in [`docs/guide.md`](docs/guide.md).

My friends and I are looking for our first apartment for this spring on a tight budget. On tours I kept wondering about what I couldn't see. Does the heat actually work in January? Has the city cited this building? Who really owns it, and how do their other buildings look?

All of that is public, but it's spread across several city datasets that no renter is going to cross-reference by hand. So I'm building a tool that does it: **paste an address (or a whole listing) and get one report.**

- **The building's record:** code violations and housing-related 311 complaints, grouped into heat, pests, mold/leaks, fire safety, structural and more, and ranked against every residential building in Boston.
- **Who owns it, really:** landlords often hold each building in a separate LLC. The tool links owners that share a tax-bill mailing address into one *owner network* and shows that landlord's whole portfolio and track record.
- **Questions to ask on the tour,** generated from the evidence. Example: *"How is the unit heated, and what was fixed after the heat complaints?" (5 heat-related records, in 2 different winters).*
- **A shortlist** to compare places side by side, with rent per person.

![Report for a building (synthetic sample data)](docs/img/report_sample.png)
<sub>Screenshot from the synthetic development dataset. Addresses and owners are fake.</sub>

> **Status (Dec 2026):** the pipeline runs on **real** Boston data: 98.7% of code violations and 96.6% of housing 311 complaints are matched to a building. Next: a nightly pipeline and a public website (Next.js). See the [roadmap](#roadmap) and the [project guide](docs/guide.md).

---

## How it works

```mermaid
flowchart LR
    subgraph Analyze Boston open data
        A[Property assessment<br/>owners + mailing addresses]
        S[SAM addresses<br/>official address list]
        V[Building & property<br/>violations]
        R[311 service requests]
    end
    A & S & V & R -->|python -m ingest<br/>CKAN API → Parquet| RAW[(data/raw<br/>Parquet)]
    RAW --> STG[dbt staging<br/>types + cleanup]
    STG --> ADDR[address index<br/>+ matching]
    STG --> OWN[owner networks<br/>entity resolution]
    ADDR & OWN --> MART[(marts in DuckDB<br/>lots · landlords · events)]
    MART --> APP[Streamlit app]
```

| Layer | Tool | What happens |
|---|---|---|
| **Ingest** | Python, CKAN API | Finds the right files for each dataset (e.g. the newest fiscal year), skips files that haven't changed, and stores everything as text in Parquet. |
| **Transform** | dbt + DuckDB | SQL models clean, match and aggregate the data. 39 data tests run on every build, including a check that alerts when address matching gets worse. |
| **Address matching** | SQL | Turns "45 hemenway street apt 3" and "45 HEMENWAY ST" into the same key. Boston has duplicate street names across neighborhoods, so a key is only used when it points to exactly one building. |
| **Owner networks** | dbt Python model | Links owners through shared mailing addresses, grouped with union-find. Big management companies and law firms are excluded as links so unrelated landlords aren't merged. |
| **App** | Streamlit | Address search with typo tolerance, building report, landlord lookup, shortlist. |

Start here: [`docs/guide.md`](docs/guide.md) · more detail: [`docs/how_it_works.md`](docs/how_it_works.md) · design decisions: [`docs/decisions.md`](docs/decisions.md) · data sources and caveats: [`docs/data_sources.md`](docs/data_sources.md)

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
make setup

make sample     # build on fake data (10 seconds), then:
make app        # http://localhost:8501

make all        # the real thing: download city data, build, test, export
make docs       # dbt's lineage graph of every model
```

## What it can't tell you

- **No record doesn't mean no problem.** Plenty of issues never get reported to the city.
- A closed violation doesn't always mean the problem was fixed.
- Ownership reflects the latest assessment date (January 1), so recent sales can lag.
- Owner networks are **inferred** from public records. They're leads, not legal findings.

## Roadmap

- [x] Ingestion from the Analyze Boston API, with change detection
- [x] dbt pipeline: staging → address matching → owner networks → marts, with data tests
- [x] App: address search, building report, tour questions, landlord lookup, shortlist
- [x] CI: full pipeline and tests on every push
- [x] First real-data run: verify columns, reach 95%+ of records matched to a building
- [ ] Spot-check owner networks by hand against the state corporations registry
- [x] 311 data for 2025+ (already published in the main dataset)
- [ ] Nightly pipeline in GitHub Actions, publishing only when every data test passes
- [ ] Public website: Next.js on Vercel, served from Postgres (Supabase)
- [ ] Landlord pages and a shareable side-by-side Compare view
- [ ] Commute times for each person
- [ ] Model: predict which buildings will get new violations next year (validated on held-out years)
- [ ] Write-up: who are Boston's landlords with the most violations?

## Data

All data comes from [Analyze Boston](https://data.boston.gov), the City of Boston's open data portal, under the ODC Public Domain Dedication and License. This project isn't affiliated with the City of Boston.
