# CLAUDE.md: project context for AI coding sessions

## What this is
**LeaseLens**: a background-check tool for Boston rental apartments. Paste an address or listing → report on code violations, housing 311 complaints, who owns the building (with LLCs linked into owner networks), and questions to ask on the tour. Built for my own apartment search with friends (moving in May), and as a portfolio project for **data engineering / data science** roles.

## How I want to work
- **I'm learning.** Explain *why* before big changes. Prefer small, readable steps over clever ones. When you introduce a new concept (a window function, a dbt feature, an algorithm), add a one-line explanation in a comment or tell me.
- **I make the decisions.** For anything that changes data semantics (matching rules, thresholds, scoring), propose options with trade-offs and wait for me to choose. Log the decision in `docs/decisions.md`.
- Keep `docs/how_it_works.md` accurate when the architecture changes.
- `docs/guide.md` is my learning hub: keep its build log, key numbers, decisions table and concepts list current (done in `/wrap-up`).
- Never commit data files, `data/`, `data_sample/`, or secrets.

## Stack
Python 3.11+ · DuckDB · dbt-core + dbt-duckdb · pytest · GitHub Actions. Versions are pinned in `requirements.txt`.
**Planned (decision #9):** Postgres on Supabase as the serving layer · Next.js + Tailwind + shadcn/ui in `web/` on Vercel. Streamlit (`app/`) is the prototype and is removed once the site reaches parity.

## Layout
```
config/sources.yml        which city datasets/files to download + expected columns
ingest/__main__.py        CKAN API → data/raw/<source>/*.parquet (all text columns)
transform/                dbt project
  dbt_project.yml         vars: street suffixes, owner-name noise words, complaint categories, thresholds
  macros/udfs.sql         DuckDB SQL functions (norm_street, zip5, norm_owner, categorize...) used by models AND app
  macros/match_to_lot.sql shared address → lot matching
  models/staging/         one view per source: types + cleanup
  models/intermediate/    address index/keys, matched records, owner networks (Python model)
  models/marts/           tables the app reads (mart_*)
  tests/                  custom generic tests + singular tests
leaselens/                      Python used by the app: address parsing, search, tour questions, db connection
app/streamlit_app.py      the app
scripts/                  sample-data generator, app-db export
tests/                    pytest (unit + end-to-end on sample data)
docs/                     guide.md (start here), how_it_works.md, decisions.md, data_sources.md
```

## Commands
- `make sample`: build everything on fake data (no network). Use this to check changes quickly.
- `make test`: pytest (run `make sample` first).
- `make all`: real pipeline: `ingest` → `check` → `build` → `export`.
- `make app`: run Streamlit.
- dbt directly: `cd transform && dbt build --profiles-dir . [-s model_name+]`. Set `LEASELENS_DATA_DIR=../data_sample` for sample data.

## Conventions
- SQL: lowercase keywords, CTEs, one model = one clear purpose, a comment at the top saying what a row is.
- Models get tests in the `_*.yml` next to them. New matching logic gets a test that measures its effect.
- Shared cleanup goes in `macros/udfs.sql`, never duplicated in Python.
- DuckDB regex is RE2: no lookaheads or backreferences.
- Lambdas in DuckDB use `lambda x: ...`, not `x -> ...`.

## Current status / next tasks
The real pipeline runs: `make check` passes on all 8 city files and `make build` passes on real data (Dec 9, 2026). Match rates: 98.7% of violations, 96.6% of housing 311 requests. The 2025 and 2026 311 files are in the main dataset, so no `extra_urls` are needed.

Roadmap (decision #9). Work on a branch per step; every PR gets CI and, once `web/` exists, a Vercel preview link.
- **Phase 0:** commit the real-data fixes, push, PR, CI green.
- **Phase 1, finish the data:** decide how to resolve addresses that sit on several lots (options A/B/C: never guess / the lot whose own assessment address matches / then the only residential lot). Review owner networks (the 20 largest, plus a sample around `max_owners_per_mailing_address`). Tune `vars.categories`. Nightly GitHub Action with the quality gate.
- **Phase 2, serving layer:** Supabase Postgres, a load script for the marts, a search table (address variants, `pg_trgm`).
- **Phase 3, site v1:** design system first, then home + search + building report. First live link.
- **Phase 4:** landlord page, Compare (shareable URL), link-preview images per building, methodology & data-health page.
- **Phase 5:** mobile polish, accessibility, a browser smoke test, a README with screenshots, dbt docs on GitHub Pages.
- **Later:** violation-prediction model; commute times.

Open question for me to decide: show private individuals' names as owners, or only companies and trusts ("individual owner" otherwise)?
