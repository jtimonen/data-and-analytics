# Time series forecasting

## 1. Technologies and skills

**Azure Blob Storage** keeps each version of a time series with its forecast and model scores. **SQLite** handles corrections. **Spark MLlib** fits a regression with a time trend and a separate effect for each calendar month. The pipeline checks whether it predicts the next 12 months more accurately than two simple alternatives.

## 2. Data flow

1. **Collect the observations.** Python requests [monthly birth statistics](https://pxdata.stat.fi/PxWeb/pxweb/en/StatFin/synt/12dl.px/) from the Statistics Finland API and checks that each year's counts add up to its published total. The pipeline also accepts a CSV from a reporting system.
2. **Apply revisions.** An agency can revise a figure months after publication. SQLite identifies each observation by series and month so a correction replaces the old value. A gap in the combined history rolls back the import.
3. **Store a snapshot.** `publish.py` uploads the complete history to a private container and verifies the bytes on readback. The model version and a hash of the history determine the path. A correction creates a new version. A retry reuses the same files.
4. **Compare forecasts.** `forecast.py` runs locally in PySpark. At each of up to nine annual cutoffs it predicts the next year using only earlier observations. It compares MLlib regression with repeating last year and averaging each calendar month. The regression and averages use up to five recent years so older trends carry less weight.
5. **Select and test.** The lowest mean absolute error across those cutoffs wins. The final 12 observed months stay out of model selection, providing a separate test. The pipeline then uses the latest observations to forecast the next year and uploads the forecast and scores.

<details>
<summary>Forecast preview</summary>

![Monthly live births in Finland and the 12-month forecast from the published history](forecast.png)

Repeating last year's values narrowly beat the regression in validation. The monthly averages performed best in the final year. Keeping that year separate shows how the selected method fared on unseen data.

</details>

## 3. Setup and run

Use Python 3.12 with SQLite 3.37 or newer and JDK 17 or 21 with `JAVA_HOME` set. Run from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 03-time_series_forecasting/requirements.txt
```

### Run with Microsoft Azure

1. In an Azure Storage account, create a private Blob container. Use an identity with permission to read container properties and read and write blobs. Storage and requests can incur charges.
2. Install the Azure CLI. Sign in and substitute your resource names below.

```sh
az login
ACCOUNT=yourstorageaccount
CONTAINER=your-private-container
python 03-time_series_forecasting/pipeline.py --statfin --work-dir ../analytics-data \
  --account "$ACCOUNT" --container "$CONTAINER"
```

3. Open the directory printed by the command. It contains `history.csv`, `forecast.csv`, `metrics.csv` and `forecast.png`. In the container, look for the three CSVs under `monthly/statfin-12dl/<version>/`.

After each release, rerun the Python command with the same working directory so it updates `series.sqlite`. A scheduler on the computer running Python can invoke the same command with an authenticated Azure CLI session.

### Run locally with Azurite

With Node.js 22 installed, start the Blob emulator in another terminal. Its in-memory storage lasts until you stop it.

```sh
npx --yes --package azurite azurite-blob --inMemoryPersistence --disableTelemetry --blobHost 127.0.0.1
```

In the activated Python environment, omit the Azure options to use the emulator. The first command still downloads the public series. The second tests a retry, a correction and a new month.

```sh
python 03-time_series_forecasting/pipeline.py --statfin --work-dir ../analytics-data
python 03-time_series_forecasting/check_pipeline.py
```

<details>
<summary>Use your own series</summary>

Export a CSV with the header `month,value`, YYYY-MM dates and numeric values. The first import needs 48 consecutive months for training, validation and testing. Later files can contain only new or corrected months. Keep the same series name.

```sh
python 03-time_series_forecasting/pipeline.py --input ../orders.csv --series orders --work-dir ../analytics-data
sqlite3 ../analytics-data/series.sqlite 'SELECT * FROM annual_changes ORDER BY month DESC LIMIT 12'
```

Append `--account "$ACCOUNT" --container "$CONTAINER"` to the Python command to use Azure.

</details>

<details>
<summary>Query the hospital follow-up report with Azure Synapse serverless SQL</summary>

The separate `publish.py` command checks monthly counts before uploading them. Provide the expected specialties so an unexpected label or missing group fails validation.

```sh
python 03-time_series_forecasting/publish.py ../results/follow_up.csv --specialties cardiology neurology --check
python 03-time_series_forecasting/publish.py ../results/follow_up.csv --specialties cardiology neurology \
  --account "$ACCOUNT" --container "$CONTAINER"
```

In `follow_up.sql`, replace `<account>`, `<report-container>` and `<report-path>` with your storage names and the printed blob path. Run it in Synapse with access to the private container.

`patient_episodes.sql` is a separate query for repeat admissions. It requires Parquet files already stored under `episodes/` in a restricted container. Set `<account>` and `<restricted-container>` before running it. The publisher only sends aggregate counts.

</details>
