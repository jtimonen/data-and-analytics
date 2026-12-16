# Time series forecasting

## 1. Technologies and skills

**Azure Blob Storage** keeps each version of a monthly series alongside its forecast. **Python and SQLite** handle imports and corrections. **R** compares seasonal models on past years and forecasts the next 12 months.

## 2. Data flow

1. **Collect the observations.** Python requests [monthly birth statistics](https://pxdata.stat.fi/PxWeb/pxweb/en/StatFin/synt/12dl.px/) from the Statistics Finland API and checks that each year's counts add up to its published total. The pipeline also accepts a CSV from a reporting system.
2. **Apply revisions.** An agency can revise a figure months after publication. SQLite identifies each observation by series and month so a correction replaces the old value. A gap in the combined history rolls back the import.
3. **Publish the history.** `publish.py` uploads the complete series to a private container and reads it back to verify the bytes. A hash of the history determines the storage path. A correction produces a new version while an unchanged import reuses the previous one.
4. **Forecast from the stored data.** `forecast.R` runs on the same computer as Python. It compares last year's values, monthly averages and a seasonal trend model. It holds back the last year to measure error on data unseen during model selection, then refits on the full history. Python uploads the forecast CSV and saves the chart locally.

<details>
<summary>Forecast preview</summary>

![Monthly live births in Finland and the 12-month forecast from the published history](forecast.png)

The chart shows mean absolute error in births per month.

</details>

## 3. Setup and run

Use Python 3.12 with SQLite 3.37 or newer and R. Run the commands from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 03-time_series_forecasting/requirements.txt
Rscript -e 'install.packages(c("ggplot2", "ragg"), repos="https://cloud.r-project.org")'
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

3. Open the directory printed by the command. It contains `history.csv`, `forecast.csv` and `forecast.png`. In the container, look for the two CSVs under `monthly/statfin-12dl/<version>/`.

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
