# Time series forecasting

## 1. Technologies and skills

**Azure Blob Storage** keeps each version of a time series with its forecast and model scores. **SQLite** handles corrections. **Spark MLlib** fits a regression with a time trend and a separate effect for each calendar month. The pipeline checks whether it predicts the next 12 months more accurately than two simple alternatives.

## 2. Data flow

**Each run of `pipeline.py` refreshes the entire forecast.** A command or an external scheduler starts the run. Python and Spark run locally. Azure stores the data and results.

| Component | Input and output |
| --- | --- |
| `monthly.py` | Downloads [monthly births](https://pxdata.stat.fi/PxWeb/pxweb/en/StatFin/synt/12dl.px/) from Statistics Finland and checks annual totals, or reads a supplied CSV. |
| `monthly.sql` | Defines the SQLite tables and the `annual_changes` view. The importer updates records by series and month and rolls back an import if it leaves gaps. |
| `publish.py` | Uploads the complete history to a private container and verifies the bytes on readback. The model version and a hash of the history identify each snapshot, so corrections preserve previous forecasts. |
| `forecast.py` | Uses the stored snapshot to compare seasonal regression, repeating last year's values and averaging each calendar month. |
| `report.py` | Writes the forecast, model scores and chart. The pipeline uploads the two result CSVs and keeps the chart locally. |

At up to nine annual cutoffs, each model predicts the following year from earlier observations. The regression and monthly averages use up to five recent years. The model with the lowest mean absolute error wins. The final 12 observed months stay out of selection so they provide an independent test before the next forecast.

<details>
<summary>Forecast preview</summary>

![Monthly live births in Finland and the 12-month forecast from the published history](forecast.png)

Repeating last year's values narrowly beat the regression in validation. The monthly averages performed best in the final year. Keeping that year separate shows how the selected method fared on unseen data.

</details>

## 3. Setup and run

**User flow**

1. Choose the Statistics Finland series or your own CSV, and a private Azure container or the local Azurite emulator.
2. Run the pipeline. Open `forecast.png` in the printed directory to see the next 12 months and compare validation and final-year errors.
3. Use `forecast.csv` for planning and `metrics.csv` to check the selected model. Rerun after each release with the same working directory to update `series.sqlite`. Each version includes its own `history.csv`.

**Local setup**

Use Python 3.12 with SQLite 3.37 or newer and JDK 17 or 21 with `JAVA_HOME` set. From the repository root, install the Azure, Spark and plotting dependencies in `requirements.txt`.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 03-time_series_forecasting/requirements.txt
```

**Microsoft Azure**

1. In an Azure Storage account, create a private Blob container. Use an identity with permission to read container properties and read and write blobs. Storage and requests can incur charges.
2. Install the Azure CLI. Sign in and substitute your resource names below.

```sh
az login
ACCOUNT=yourstorageaccount
CONTAINER=your-private-container
python 03-time_series_forecasting/pipeline.py --statfin --work-dir ../analytics-data \
  --account "$ACCOUNT" --container "$CONTAINER"
```

The three CSVs appear under `monthly/statfin-12dl/<version>/`. A scheduled command needs a valid Azure CLI session.

**Local alternative with Azurite**

With Node.js 22 installed, start the Blob emulator in another terminal. Its in-memory storage lasts until you stop it.

```sh
npx --yes --package azurite azurite-blob --inMemoryPersistence --disableTelemetry --blobHost 127.0.0.1
```

In the activated Python environment, omit the Azure options to use the emulator. The first command downloads the public series. The optional `check_pipeline.py` integration test verifies a retry, a correction and a new month using a separate synthetic series.

```sh
python 03-time_series_forecasting/pipeline.py --statfin --work-dir ../analytics-data
python 03-time_series_forecasting/check_pipeline.py
```

<details>
<summary>Use your own series</summary>

Export a CSV with the header `month,value`, YYYY-MM dates and numeric values. The first import needs 48 consecutive months for training, validation and testing. Later files can contain only new or corrected months. Keep the same series name.

```sh
python 03-time_series_forecasting/pipeline.py --input ../orders.csv --series orders --work-dir ../analytics-data
sqlite3 ../analytics-data/series.sqlite "SELECT * FROM annual_changes WHERE series='orders' ORDER BY month DESC LIMIT 12"
```

Append `--account "$ACCOUNT" --container "$CONTAINER"` to the Python command to use Azure. To validate and export a series without forecasting or contacting storage, run the importer separately.

```sh
python 03-time_series_forecasting/monthly.py --input ../orders.csv --series orders --database ../analytics-data/series.sqlite > ../history.csv
```

</details>

<details>
<summary>Query the hospital follow-up report with Azure Synapse serverless SQL</summary>

This optional path uses the output of `02-hospital_follow_up`. It lets an analyst reproduce the rates in Synapse without running Spark. The `publish.py` command checks monthly counts before uploading them. Supply the specialties in your export so unexpected labels or missing groups fail validation.

```sh
python 03-time_series_forecasting/publish.py ../results/follow_up.csv --specialties cardiology neurology --check
python 03-time_series_forecasting/publish.py ../results/follow_up.csv --specialties cardiology neurology \
  --account "$ACCOUNT" --container "$CONTAINER"
```

In `follow_up.sql`, replace `<account>`, `<report-container>` and `<report-path>` with your storage names and the printed blob path. Run it in Synapse with access to the private container.

`patient_episodes.sql` counts discharges, visits and readmissions by person. It requires Parquet files already stored under `episodes/` in a restricted container. Set `<account>` and `<restricted-container>` before running it. The publisher only sends aggregate counts.

</details>

<details>
<summary>Check code changes locally</summary>

`test_monthly.py` checks imports and corrections. `test_forecast.py` checks that the held-out year cannot affect model selection. `test_publish.py` checks validation, access settings and retries with simulated storage.

```sh
python -m unittest discover -s 03-time_series_forecasting -v
```

</details>
