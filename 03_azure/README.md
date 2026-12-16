# Monthly forecasting with Azure Blob Storage

Refresh a monthly series from a CSV or the Statistics Finland API. Each run updates SQLite, publishes a versioned snapshot to Blob Storage and fits the forecast using the downloaded snapshot. It saves a chart locally and publishes the next 12 monthly predictions.

| File | Purpose |
| --- | --- |
| `pipeline.py` | Run the import, storage checks and forecast in order. |
| `monthly.py` and `monthly.sql` | Validate input, apply corrections without duplicating months and calculate year-over-year changes. |
| `publish.py` | Authenticate, reject public containers and verify uploaded bytes by reading them back. |
| `forecast.R` | Compare seasonal models on past years, test on a held-out year and refit the selected model. |

## Run locally with Azurite

Use Python 3.12, Node.js 22 and R with **ggplot2** and **ragg**. In one terminal, start the Blob Storage emulator. It keeps data in memory until you stop it.

```sh
npx --yes --package azurite@3.35.0 azurite-blob --inMemoryPersistence --disableTelemetry --blobHost 127.0.0.1
```

In another terminal, run from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 03_azure/requirements.txt
python 03_azure/pipeline.py --statfin --work-dir ../analytics-data
```

The public source is [Statistics Finland, live births by month, table 12dl](https://pxdata.stat.fi/PxWeb/pxweb/en/StatFin/StatFin__synt/12dl.px/). The importer reconciles each year's monthly counts with its published total.

<details>
<summary>Forecast output for the public series</summary>

![Monthly live births in Finland and the 12-month forecast from the published history](forecast.png)

The R script compares seasonal baselines and a trend model using rolling 12-month forecasts. It reserves the last year for an independent error estimate and refits the selected model on the full history. The chart shows mean absolute error in the original units.

</details>

## Use your own series

Provide the header `month,value` and at least 48 consecutive months of numeric observations. Use YYYY-MM dates. Reuse the series name to append months or correct previous values. The import rolls back if the combined history has gaps.

```sh
python 03_azure/pipeline.py --input ../orders.csv --series orders --work-dir ../analytics-data
```

The working directory contains `series.sqlite`. Each version of the series has its own folder with `history.csv`, `forecast.csv` and `forecast.png`. To inspect the latest changes in SQLite, run

```sh
sqlite3 ../analytics-data/series.sqlite 'SELECT * FROM annual_changes ORDER BY month DESC LIMIT 12'
```

To test a separate series, retries and corrections against the running emulator, run `python 03_azure/check_pipeline.py`.

## Run with Azure Storage

Sign in with `az login`. Add `--account NAME --container NAME` to the same command to use an existing private container with read and write access. Storage and requests may incur charges. Only the monthly history and forecast CSVs are uploaded.

<details>
<summary>Optional Synapse SQL queries for the PySpark project</summary>

`publish.py` also accepts monthly follow-up counts. Specify the permitted specialties when uploading a custom report.

```sh
python 03_azure/publish.py ../results/follow_up.csv --specialties cardiology neurology --check
```

Remove `--check` to publish the validated CSV. Add the same Azure options to target cloud storage. In `follow_up.sql`, replace `<account>` and `<report-container>` with those names and `<report-path>` with the blob path printed by the uploader.

`patient_episodes.sql` counts repeat admissions from Parquet. Set `<account>` and `<restricted-container>` to the location of the `episodes/` directory. The publisher never transfers patient-level files. Run the queries in Synapse serverless SQL. Azurite only emulates storage.

</details>
