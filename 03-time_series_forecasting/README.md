# Time series forecasting

## 1. Technologies and skills

**Azure Blob Storage** keeps each 12-month forecast alongside its input data and model evaluation scores. **SQLite** tracks new and corrected observations. **Spark MLlib** fits a regression with a time trend and a separate effect for each calendar month. The pipeline compares this model with two simpler ways to predict seasonal patterns.

## 2. Data flow

An analyst starts `pipeline.py` after a data release, or an external scheduler runs the same command. Python and Spark run locally. Each run updates the history in `series.sqlite` and generates a new 12-month forecast.

| Component | Input and output |
| --- | --- |
| `monthly.py` | Downloads [monthly births](https://pxdata.stat.fi/PxWeb/pxweb/en/StatFin/synt/12dl.px/) from Statistics Finland and checks annual totals, or reads a supplied CSV. |
| `monthly.sql` | Defines the SQLite tables and the `annual_changes` view. The importer updates records by series and month and rolls back an import if it leaves gaps. |
| `publish.py` | Uploads `history.csv` and verifies it by reading it back. The model version and a hash of the history identify each snapshot, so corrections preserve previous forecasts. |
| `forecast.py` | Compares seasonal regression against two baselines using the stored history. One repeats last year's values. The other averages past values for each calendar month. |
| `report.py` | Writes predictions and model errors to separate CSVs and plots the forecast alongside recent observations. |

At up to nine annual cutoffs, each model predicts the following year from earlier observations. The regression and monthly averages use up to five recent years. The pipeline selects the model with the lowest mean absolute error on these validation years. It reserves the final 12 observed months for an independent test, then uses the selected method to forecast the next 12 months.

<details>
<summary>Forecast preview</summary>

![Monthly live births in Finland and the 12-month forecast from the published history](forecast.png)

Repeating last year's values narrowly beat the regression in validation. The monthly averages performed best in the final year. Keeping that year separate shows how the selected method fared on unseen data.

</details>

## 3. Setup and run

Choose a private Azure container or the local Azurite emulator. Both examples use the Statistics Finland series. Reuse the same working directory after each release so `series.sqlite` retains earlier observations.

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

A scheduled command needs a valid Azure CLI session.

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

**Read the forecast**

Open `forecast.png` in the directory printed by `pipeline.py`. It shows four years of observations and the next year's predictions. The chart stays local. The three CSVs also appear in the container under `monthly/statfin-12dl/<version>/`.

- `forecast.csv` gives one prediction per month.
- `metrics.csv` marks the chosen model in `selected`. Compare `validation_mae` with `holdout_mae` to see how its average error changed in the final observed year.
- `history.csv` contains the exact observations used for this forecast, even if the source later revises them.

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
<summary>Calculate hospital follow-up rates in Azure Synapse serverless SQL</summary>

This separate query uses `follow_up.csv` from `02-hospital_follow_up`. It calculates observed and standardised monthly rates directly from counts by specialty. The commands below assume the hospital pipeline wrote its files to `../results/`. Supply the specialties in your CSV so `publish.py` can reject unexpected labels or missing groups before upload.

```sh
python 03-time_series_forecasting/publish.py ../results/follow_up.csv --specialties cardiology neurology --check
python 03-time_series_forecasting/publish.py ../results/follow_up.csv --specialties cardiology neurology \
  --account "$ACCOUNT" --container "$CONTAINER"
```

In `follow_up.sql`, replace `<account>`, `<report-container>` and `<report-path>` with the storage account, private container and printed blob path. Run the query in Synapse. Each row gives the counts and both percentages for one discharge month.

`patient_episodes.sql` uses individual discharge records already stored as Parquet under `episodes/` in a restricted container. Set `<account>` and `<restricted-container>` before running it. For each person, it counts eligible discharges and how many led to a visit, a readmission or a readmission without a prior visit. The `publish.py` command above uploads only the monthly counts CSV.

</details>

<details>
<summary>Check code changes locally</summary>

`test_monthly.py` checks imports and corrections. `test_forecast.py` checks that the held-out year cannot affect model selection. `test_publish.py` checks validation, access settings and retries with simulated storage.

```sh
python -m unittest discover -s 03-time_series_forecasting -v
```

</details>
