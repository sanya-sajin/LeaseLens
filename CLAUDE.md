# CLAUDE.md: project context for AI coding sessions

## What this is
**LeaseLens**: a background-check tool for Boston rental apartments. Paste an address or listing → report on code violations, housing 311 complaints, who owns the building (with LLCs linked into owner networks), and questions to ask on the tour. Built for my own apartment search with friends (moving in May), and as a portfolio project for **data engineering / data science** roles.

## How I want to work
- **I'm learning.** Explain *why* before big changes. Prefer small, readable steps over clever ones. When you introduce a new concept (a window function, a dbt feature, an algorithm), add a one-line explanation in a comment or tell me.
- **I make the decisions.** For anything that changes data semantics (matching rules, thresholds, scoring), propose options with trade-offs and wait for me to choose. Log the decision in `docs/decisions.md`.
- Keep `docs/how_it_works.md` accurate when the architecture changes.
- Never commit data files, `data/`, `data_sample/`, or secrets.

## Stack
Python 3.11+ · DuckDB · dbt-core + dbt-duckdb · Streamlit · pytest · GitHub Actions. Versions are pinned in `requirements.txt`.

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
docs/                     how_it_works.md, decisions.md, data_sources.md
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
Pipeline and app are tested end to end **on synthetic data only**. Next, in order:
1. First real run: `make list`, then `make ingest`, then `make check`. Fix any staging models whose columns don't match (see `docs/data_sources.md` → "Unverified assumptions").
2. `make build`. Look at `mart_data_freshness` and the unmatched records. Improve matching until 95%+ of violations and 311 records match a building.
3. Find where post-2024 311 data is published (Boston's new 311 system). Add it to `extra_urls`; the staging model may need a second branch for the new schema.
4. Review owner networks: the 20 largest, plus a sample around the `max_owners_per_mailing_address` threshold. Spot-check a few in the MA corporations search.
5. Tune `vars.categories` against the real 311 request types and violation descriptions.
6. Deploy to Streamlit Community Cloud (ship `data/app.duckdb`; check its size).
7. Shared shortlist on Google Sheets, then commute times, then a violation-prediction model.
