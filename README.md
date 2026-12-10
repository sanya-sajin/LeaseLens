# LeaseLens

**A background check for Boston apartments, built from the city's own public records.**

[![Live pipeline status](https://img.shields.io/badge/live-pipeline%20status-b4432c)](https://sanya-sajin.github.io/LeaseLens/)
[![nightly](https://github.com/sanya-sajin/LeaseLens/actions/workflows/nightly.yml/badge.svg)](https://github.com/sanya-sajin/LeaseLens/actions/workflows/nightly.yml)
[![ci](https://github.com/sanya-sajin/LeaseLens/actions/workflows/ci.yml/badge.svg)](https://github.com/sanya-sajin/LeaseLens/actions/workflows/ci.yml)

**🔗 Live:** [sanya-sajin.github.io/LeaseLens](https://sanya-sajin.github.io/LeaseLens/): the pipeline's status page, rebuilt every night from real City of Boston data · [data model & lineage (dbt docs)](https://sanya-sajin.github.io/LeaseLens/dbt/)
**🚧 In progress:** the renter-facing website in [`web/`](web/) (Next.js on Vercel). Its design system, typo-tolerant search and first building report are built and tested in CI against a real Postgres, and the first version is live at [lease-lens-six.vercel.app](https://lease-lens-six.vercel.app).

`Python` · `SQL` · `dbt` · `DuckDB` · `Postgres (Supabase)` · `GitHub Actions` · `pytest` · `TypeScript` · `Next.js` · `Tailwind` · `Vercel`

---

## Why I'm building this

My friends and I are moving into our first apartment together in May, on a tight budget. On every tour I kept wondering about what I couldn't see. Does the heat actually work in January? Has the city cited this building? Who really owns it, and how do their other buildings look?

All of that is public. It's just spread across separate city datasets that were never designed to be joined, and no renter is going to cross-reference them by hand. So I'm building the tool I wanted: **paste an address (or a whole listing) and get one report.**

- **The building's record:** code violations and housing-related 311 complaints, grouped into heat, pests, mold/leaks, fire safety, structural and more, and ranked against Boston buildings of the same type (three-family homes vs. three-family homes).
- **Who owns it, really:** landlords often hold each building in a separate LLC. LeaseLens links owners that share a tax-bill mailing address into one *owner network*, and shows that landlord's whole portfolio and track record.
- **Questions to ask on the tour,** generated from the evidence. Example: *"How is the unit heated, and what was fixed after the heat complaints?" (5 heat-related records, in 2 different winters).*
- **Compare** a few places side by side, with a link you can send to the group chat.

![Building report from the prototype (synthetic sample data)](docs/img/report_sample.png)
<sub>The working prototype (Streamlit), shown on the synthetic development dataset. Addresses and owners are fake.</sub>

## By the numbers (real data, Dec 2026)

| | |
|---|---|
| **City datasets joined** | 4: property assessment, official addresses (SAM), code violations, 311 requests |
| **Volume** | 184K parcels · 399K official addresses · 17.5K violations (2009–2026) · 1.36M 311 requests, 247K of them housing-related |
| **Violations matched to a building** | **98.9%** (94.8% by the city's own address ID, the rest by address matching) |
| **Housing 311 complaints matched** | **98.0%**, up from 96.6% after a tie-break rule ([decision #10](docs/decisions.md)) that recovered 3,395 complaints |
| **Owner networks** | 6,647 networks that tie together 2+ differently named owners, covering 32K parcels |
| **Quality gate** | 15 dbt models, 25 data tests, a schema-drift check and 28 pytest tests, all of which must pass before anything is published; the website is built and smoke-tested against a test database on every push |
| **Serving database** | ~1.1M rows across 6 tables in Postgres, swapped in atomically every night |
| **Buildings ranked** | 78,797 against buildings of the same type; 3,463 landlords ([decision #12](docs/decisions.md)) |

## Architecture

```mermaid
flowchart LR
    subgraph city [Analyze Boston open data]
        A[Property assessment]
        S[SAM addresses]
        V[Code violations]
        R[311 requests]
    end
    city -->|Python · CKAN API<br/>incremental download| RAW[(Parquet<br/>raw, all text)]
    RAW --> CHK{schema<br/>check}
    CHK --> DBT[dbt + DuckDB<br/>staging → matching →<br/>owner networks → marts]
    DBT --> GATE{24 data<br/>tests}
    GATE -->|all pass| PG[(Postgres on Supabase<br/>atomic schema swap)]
    GATE -->|all pass| PAGE[Status page + dbt docs<br/>GitHub Pages]
    PG -->|read-only login| WEB[Next.js site on Vercel<br/><i>in progress</i>]
```

All of it runs **every night in GitHub Actions** ([`nightly.yml`](.github/workflows/nightly.yml)). Each step only runs if the one before it succeeded, so if the city renames a column or a test fails, nothing is published and the site keeps the last good data.

| Layer | Tools | What it does |
|---|---|---|
| **Ingest** | Python, CKAN API | Discovers each dataset's files through the API (e.g. the newest fiscal year), skips unchanged files using a manifest, and lands everything as **all-text Parquet** so bad values can't crash a download. |
| **Schema check** | Python, DuckDB | Compares every file's columns against a contract in [`config/sources.yml`](config/sources.yml). On the first real run it caught 4 mismatches between the city's documentation and its actual files. |
| **Transform** | dbt, DuckDB | Staging views cast and clean; intermediate models build the address index, match records to buildings and resolve owner networks; marts are the tables the app reads. |
| **Quality gate** | dbt tests, pytest | Uniqueness, accepted values, match-rate floors, and singular tests that check a matching rule did what it claims. |
| **Serving** | Postgres (Supabase), psycopg | Copies the marts with `COPY`, builds indexes (including a **trigram index** for typo-tolerant search), and swaps the new schema in **inside one transaction**. |
| **Site** | Next.js, TypeScript, Tailwind, shadcn/ui | Server-rendered pages that query Postgres through a **read-only login**; typo-tolerant search with `pg_trgm`; every query cached for an hour, since the data changes nightly. |
| **CI** | GitHub Actions | On every push: generates fake data, builds the whole pipeline, publishes it to a throwaway Postgres 17, runs every test against it, then builds the website and smoke-tests search and a building report. |

## The interesting problems

**1. Entity resolution: messy addresses → buildings.**
Violations and 311 complaints arrive as typed-in addresses: `45 hemenway street apt 3`, `45 HEMENWAY ST #3`, `45 Hemenway St.`. They have to land on the right *lot* (a building, not a condo unit). Matching runs as a cascade, most reliable method first, and every record keeps the method that matched it:
1. the city's own address ID, when the record has one (94.8% of violations);
2. house number + normalized street + ZIP, used **only if it points to exactly one lot**;
3. if it points to several (usually a building plus a side lot), the lot whose own tax record carries that address;
4. house number + street when that street name is unique citywide (Boston repeats street names across neighborhoods).

Cleanup lives in one set of SQL functions ([`macros/udfs.sql`](transform/macros/udfs.sql)) used by the pipeline *and* the search box, so they can't drift apart. Each new rule gets its effect measured on real data before it's merged ([decisions #10](docs/decisions.md)).

**2. Owner networks: LLCs → landlords.**
Owners that share a tax-bill mailing address are linked, and the connected components (found with **union-find** in a [dbt Python model](transform/models/intermediate/int_owner_networks.py)) become networks. Mailing addresses shared by too many owners (law firms, banks, management companies) are treated as **hubs** and ignored, so unrelated landlords don't get merged into one blob.

**3. Never publishing bad data.**
The site reads from Postgres, not the warehouse: DuckDB is great for building, Postgres for many small concurrent reads. The [load script](scripts/load_serving_db.py) builds every table in a side schema, checks row counts against DuckDB and a minimum number of buildings, then renames schemas inside one transaction. Readers see the old data or the new data, never half of each. Every load is logged in `meta.load_runs`.

**4. Being honest about the data.**
A ranking built on 311 complaints partly measures *who complains*, not just building condition. So buildings are ranked **as a percentile among buildings of the same type**, because the city's tax file has unit counts only for condo buildings, and the report always shows the underlying records. See [what it can't tell you](#what-it-cant-tell-you).

**5. Privacy by design.**
The tax records name every owner, including private people. LeaseLens only names companies, business trusts and institutions ([decision #11](docs/decisions.md)), and it applies that rule *before* the data leaves the warehouse, so a private name never reaches the database the website reads. A data test fails the build if one ever would.

**6. One cleanup rule, two databases.**
The street-name rules ("Street" → "ST") live in one list in the dbt project. The pipeline runs them in DuckDB; the load script generates the same function for Postgres, so the website cleans a typed address exactly like the pipeline cleaned the city's records. A test feeds both engines tricky inputs and fails if they ever disagree.

## Design decisions

Every choice that changes what the data means is written down with the options and trade-offs in [`docs/decisions.md`](docs/decisions.md). A few:

| # | Decision | Why |
|---|---|---|
| 1 | DuckDB + Parquet for the pipeline | A few million rows and one developer: an in-process database is fast and free. |
| 3 | Raw layer is all text | Bad values become NULLs in SQL instead of crashing the download, and every cast is visible. |
| 5 | The *lot* is the unit of a building | Condo units are separate parcels, but renters care about the building. |
| 6 | Owner networks via shared mailing address, skipping hubs | Links one landlord's LLCs without merging strangers who share a law firm. |
| 9 | Warehouse → serving split, behind a quality gate | DuckDB builds, Postgres serves, and only tested data crosses over. |
| 10 | Break ambiguous-address ties with the lot's own tax record | +3,395 complaints matched, measured before merging, guarded by a test. |
| 11 | Name only companies and institutions as owners | Privacy by design: private names never reach the serving database. |
| 12 | Rank each building against buildings of the same type | The tax file has no unit counts outside condos; no guessed numbers. |
| 13 | The site reads Postgres server-side, through a read-only login | No credentials in the browser; a leaked password can't change anything. |

## Repo tour

```
config/sources.yml     which city datasets to download + the columns each must have
ingest/                CKAN API → data/raw/*.parquet, change detection, schema check
transform/             dbt project (DuckDB)
  macros/                shared SQL functions: address + owner-name cleanup, matching
  models/staging/        one view per source: types and cleanup
  models/intermediate/   address index, matching, owner networks (Python model)
  models/marts/          the tables the app reads
  tests/                 singular data tests
scripts/               sample-data generator, exports, Postgres load, status-page build
pages/                 the live status page (static HTML + nightly stats.json)
sql/                   the website's read-only database login
web/                   the website: Next.js + TypeScript (see web/README.md)
leaselens/             Python used by the app: address parsing, search, tour questions
app/                   Streamlit prototype
tests/                 pytest: unit, end-to-end on sample data, serving database
docs/                  guide, how it works, decisions, data sources
```

## Run it yourself

```bash
python -m venv .venv && source .venv/bin/activate
make setup

make sample     # build the whole pipeline on fake data (~10 s, no download)
make test       # pytest
make app        # the prototype at http://localhost:8501

make all        # the real thing: download city data, check, build + test, export
make publish    # copy the app tables to Postgres (needs DATABASE_URL, see .env.example)
make docs       # dbt's documentation site with the lineage graph

cd web && npm install && npm run dev   # the website (needs web/.env.local, see web/README.md)
```

## What it can't tell you

- **No record doesn't mean no problem.** Plenty of issues never get reported to the city.
- **311 reflects who complains,** not just how a building is maintained.
- A closed violation doesn't always mean the problem was fixed.
- Ownership reflects the latest assessment date (January 1), so recent sales can lag.
- Owner networks are **inferred** from public records. They're leads, not legal findings.

## Roadmap

- [x] Ingestion from the Analyze Boston API, with change detection and a schema contract
- [x] dbt pipeline: staging → address matching → owner networks → marts, with data tests
- [x] Real data: 98.9% of violations and 98.0% of housing complaints matched to a building
- [x] Prototype app: search, building report, tour questions, landlord lookup
- [x] Nightly pipeline in GitHub Actions, publishing only when every check passes
- [x] Serving layer: Postgres on Supabase with an atomic swap and typo-tolerant search
- [x] Live status page and dbt docs on GitHub Pages
- [x] Website foundation: design system, typo-tolerant search, first building report, CI smoke tests
- [ ] **Website v1 live** (Vercel): full building report with the record timeline, landlord page *(in progress)*
- [ ] Compare view with a shareable link, link-preview images per building
- [ ] Hand-check the largest owner networks against the state corporations registry
- [ ] Model: predict which buildings will get new violations next year, validated on held-out years
- [ ] Write-up: who are Boston's landlords with the most violations?

## Data

All data comes from [Analyze Boston](https://data.boston.gov), the City of Boston's open data portal, under the ODC Public Domain Dedication and License. This project isn't affiliated with the City of Boston. Details and caveats for each dataset: [`docs/data_sources.md`](docs/data_sources.md).

*Built by [Sanya Sajin](https://github.com/sanya-sajin).*
