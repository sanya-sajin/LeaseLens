# Shortcuts. Run `make help` to list them.
# (Windows without make: copy the command after the target name into your terminal.)

PY ?= python

.PHONY: help setup sample ingest list check build test app export publish site all clean docs

help:            ## show this list
	@grep -E '^[a-z]+:.*##' Makefile | sed 's/:.*## /\t/'

setup:           ## install Python dependencies (run inside your virtual environment)
	$(PY) -m pip install -r requirements.txt

sample:          ## build everything on the small FAKE dataset (no download, ~10 s)
	$(PY) scripts/make_sample_data.py --out data_sample
	cd transform && LEASELENS_DATA_DIR=../data_sample dbt build --profiles-dir . && cp target/run_results.json target/build_results.json
	$(PY) scripts/export_app_db.py --data-dir data_sample

list:            ## show which city files would be downloaded (no download)
	$(PY) -m ingest --list

ingest:          ## download Boston open data into data/raw (large: several hundred MB)
	$(PY) -m ingest

check:           ## check downloaded columns against what the models expect
	$(PY) -m ingest --check

build:           ## run all dbt models + data tests on the real data
	cd transform && dbt build --profiles-dir . && cp target/run_results.json target/build_results.json

export:          ## copy the app tables into the small data/app.duckdb
	$(PY) scripts/export_app_db.py --data-dir data

publish:         ## copy the app tables into Postgres (needs DATABASE_URL; see .env.example)
	$(PY) scripts/load_serving_db.py --data-dir data

site:            ## build the public project page into _site/ (after `make build`)
	cd transform && dbt docs generate --profiles-dir . --static
	$(PY) scripts/build_site.py --data-dir data

all: ingest check build export   ## full real-data pipeline (then `make publish`)

test:            ## Python unit + end-to-end tests (needs `make sample` first)
	$(PY) -m pytest -q

app:             ## run the app locally at http://localhost:8501
	streamlit run app/streamlit_app.py

docs:            ## open dbt's documentation site with the lineage graph
	cd transform && dbt docs generate --profiles-dir . && dbt docs serve --profiles-dir .

clean:           ## delete generated databases and dbt build output
	rm -rf data/warehouse.duckdb data/app.duckdb data_sample transform/target transform/logs
