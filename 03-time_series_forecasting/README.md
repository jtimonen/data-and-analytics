# Time series forecasting

This pipeline forecasts **monthly live births in Finland** for the year following the last published count. It uses historical data from Statistics Finland.

**Spark MLlib** fits a regression with a linear trend and a seasonal effect for each month. The pipeline tests whether it predicts births more accurately than using the same month's count last year or its average over recent years.

**SQLite** tracks new and revised counts. **Azure Blob Storage** preserves each forecast with its input data and model scores. When Statistics Finland publishes new figures, analysts can use **Azure Synapse serverless SQL** to compare past predictions with actual birth counts.

## Data flow

Statistics Finland publishes [annual birth statistics](https://stat.fi/en/statistics/synt) from Finland’s Population Information System. Its public StatFin table [12dl – Live births by month](https://pxdata.stat.fi/PxWeb/pxweb/en/StatFin/StatFin__synt/12dl.px/) gives one national count per month. Each annual update adds a full year of monthly counts.

**The analyst starts each run manually** by running `pipeline.py` with the `--statfin` option. The script requests all available years directly from the StatFin API. The same command works for the first forecast and for updates when Statistics Finland adds a year or corrects a count.

| Stage | What happens automatically |
| --- | --- |
| Download and validation | `monthly.py` reads the API’s JSON response and checks that the 12 monthly counts for each year add up to the published annual total. |
| Local history | `monthly.py` uses the tables in `monthly.sql` to insert new months and update corrected counts in `series.sqlite`. It rolls back the import if the series has gaps. |
| Forecast input | `publish.py` uploads the history as `history.csv` to Blob Storage, reads it back and verifies the contents. A change to the history creates a new version, preserving earlier forecasts. |
| Forecast and results | `forecast.py` runs locally on the verified history. `report.py` produces the chart, monthly predictions and model scores. The pipeline uploads `forecast.csv` and `metrics.csv` alongside `history.csv` and keeps the chart locally. |

**The analyst runs `score_forecast.sql` separately** in Azure Synapse once new counts are available. For example, a forecast based on data through December 2024 predicts January–December 2025. The query matches those predictions to the 2025 counts by month and calculates the mean absolute error.

### Model selection

At up to nine annual cutoffs, each model predicts the following year from earlier observations. The regression and monthly averages use up to five recent years. The pipeline selects the model with the lowest mean absolute error on these validation years. It reserves the final 12 observed months for an independent test, then uses the selected method to forecast the next 12 months.

<details>
<summary>Forecast preview</summary>

![Monthly live births in Finland and the 12-month forecast from the published history](forecast.png)

Repeating last year's values narrowly beat the regression in validation. The monthly averages performed best in the final year. Keeping that year separate shows how the selected method fared on unseen data.

</details>

## Setup and run

Choose a private Azure container or the local Azurite emulator. Both commands below fetch birth counts directly from Statistics Finland. Reuse the same working directory on subsequent runs so `series.sqlite` retains earlier observations.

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

**Local alternative with Azurite**

With Node.js 22 installed, start the Blob emulator in another terminal. Its in-memory storage lasts until you stop it.

```sh
npx --yes --package azurite azurite-blob --inMemoryPersistence --disableTelemetry --blobHost 127.0.0.1
```

In the activated Python environment, omit the Azure options to use the emulator. The first command downloads the public series. The optional `check_pipeline.py` integration test verifies retries, corrections, new months and historical cutoffs using a separate synthetic series.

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
<summary>Check an earlier forecast in Azure Synapse</summary>

When Statistics Finland adds another year of birth counts, rerun the pipeline with the same container and series. To try the comparison immediately, use the full StatFin run above and then generate a forecast using observations through December 2024.

```sh
python 03-time_series_forecasting/pipeline.py --statfin --work-dir ../analytics-data \
  --account "$ACCOUNT" --container "$CONTAINER" --through 2024-12
```

This backtest uses the counts currently in StatFin, including any corrections. Its folder starts with `backtest-2024-12-`. The full history stays intact. The same command works with Azurite if you omit `--account` and `--container`.

In Synapse Studio, open a SQL script on the built-in serverless pool. Use a Microsoft Entra account with blob read access and [permission to run `OPENROWSET`](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/develop-openrowset#security).

Paste `score_forecast.sql` and replace `<account>`, `<container>` and `<series>` (`statfin-12dl` for monthly births). Use the backtest folder name for `<forecast-version>` and the full run's folder name for `<history-version>`.

Run the query to see each month's observation, prediction and absolute error, plus the mean absolute error across matched months. Using the same run for both files returns no rows because its predictions start after its observations end.

</details>

<details>
<summary>Check code changes locally</summary>

`test_monthly.py` checks imports and corrections. `test_forecast.py` checks that the held-out year cannot affect model selection. `test_publish.py` simulates storage access and retries, then checks the scoring query's join and error calculation in SQLite. The Synapse file readers require Azure.

```sh
python -m unittest discover -s 03-time_series_forecasting -v
```

</details>
