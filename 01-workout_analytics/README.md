# Workout analytics

This **Databricks** project turns workouts from Strava, an exercise tracking app, into training reports. It uses **Lakeflow Jobs** for batch ETL, **Delta Lake** for storage and **Unity Catalog** for access control.

## What's in this folder

| File or folder | Purpose |
| --- | --- |
| `setup/setup.ipynb` | Creates the catalog, schemas and storage volume in Databricks. |
| `sample/` | Test data for a first import (`activities.csv`) and a later update (`activities.json`). No Strava account needed. |
| `deliver.py` | Uploads a Strava export or recent API results from the athlete's computer. |
| `pipeline/` | The three notebooks that load, validate and summarise workouts. |
| `dashboard.lvdash.json` | Databricks dashboard for comparing speed, climbing and seasonal activity across sports. |
| `exploration.ipynb` | Read-only notebook for investigating missing workouts and comparing weekly training hours. |
| `img/db.png` | Dashboard screenshot shown below. |
| `test_deliver.py`, `test_pipeline.py` | Local tests for uploads, transformations, plots and dashboard queries. |

## Data flow

**First import.** The athlete downloads their Strava archive and runs `deliver.py` on `activities.csv`. The script uses the Databricks CLI to upload a CSV containing seven fields per workout to `/Volumes/workouts_demo/bronze/landing/`. Routes and notes stay on the computer.

**Later updates.** With the `--days 7` option, `deliver.py` fetches the last week of workouts from the Strava API and uploads the same seven fields as JSON to the same folder. The overlap catches late uploads and can include workouts already in the archive.

**Processing.** After each upload, the athlete starts the Lakeflow job in Databricks. The job runs the three notebooks in `pipeline/` automatically, each after the previous one succeeds.

| Medallion layer | Notebook | What happens automatically |
| --- | --- | --- |
| Bronze | `01_bronze_load_py.ipynb` | PySpark appends new files to `bronze.activities_raw` and skips filenames it has already loaded. |
| Silver | `02_silver_sql.ipynb` | Spark SQL flags invalid rows in `silver.activity_checks` and keeps one valid row per workout in `silver.activities`. |
| Gold | `03_gold_sql.ipynb` | Spark SQL creates views for sport averages, monthly counts, the 100 longest workouts and changes in weekly training. |

Even valid JSON can report more time moving than the workout lasted. Silver excludes those rows. It also converts timestamps to UTC before comparing CSV and API records. Identical workouts count once. Conflicting valid measurements for one ID stop the job.

### Dashboard and exploration notebook

Refreshing the dashboard queries `gold.summary_by_sport` and `gold.summary_by_month`. The heatmap groups workouts by calendar month across years. The notebook also displays `gold.longest_activities` and `gold.weekly_training`.

<details>
<summary>Dashboard preview</summary>

![Speed and elevation by sport, with a heatmap of workouts by calendar month](img/db.png)

An elevation ratio of 0.01 means 10 metres of climbing per kilometre.

</details>

## Workspace setup

The Git folder supplies the notebooks. The Lakeflow job that connects them lives in the Databricks workspace. If you already have that job, check its notebook paths under **Tasks** and reuse it.

<details>
<summary>Set up a new workspace</summary>

1. Open `data-and-analytics` as a Databricks Git folder on `main`. Use a workspace with Unity Catalog, serverless notebooks and a SQL warehouse.
2. Run `01-workout_analytics/setup/setup.ipynb` with permission to create the catalog, schemas and volume.
3. In **Jobs & Pipelines**, create a job with any name. Add three **Notebook → Workspace** tasks from `01-workout_analytics/pipeline/` using the table above. Set Silver to depend on Bronze and Gold on Silver. Use serverless compute and one concurrent run.

</details>

## User flow

1. **Upload workouts.** Use the personal import commands below or try `sample/activities.csv` in an empty test workspace via **Catalog → workouts_demo → bronze → landing**. The job combines all uploads, so keep test files out of your personal workout history.
2. **Process the file.** Open your job in **Jobs & Pipelines**, select **Run now** and check **Runs** for three successful tasks.
3. **View the report.** The first time, download `dashboard.lvdash.json` to your computer, choose **Dashboards → Import dashboard from file** and select a SQL warehouse. After subsequent runs, refresh the dashboard.
4. **Investigate a result.** Open `exploration.ipynb` on Python compute with Matplotlib and choose **Run all**. Compare the uploaded files with Bronze, then check repeated and rejected IDs in Silver.

<details>
<summary>Check that an update works with the sample files</summary>

After processing `sample/activities.csv`, the Silver table should contain five workouts. Upload `sample/activities.json` to the same volume and run the job again. The notebook should now show six workouts in Silver. ID 101 appears three times in Bronze but counts once. ID 108 adds a ride. ID 109 has an invalid duration.

</details>

<details>
<summary>Import your Strava history and fetch recent workouts</summary>

Request an archive in **Strava → Settings → My Account** and extract `activities.csv`. Use Python 3.12 and the Databricks CLI with write access to the volume. From the repository root, substitute your workspace URL and local file.

```sh
databricks auth login --host https://YOUR-WORKSPACE --profile workouts
python3 01-workout_analytics/deliver.py --profile workouts --file ../exports/activities.csv
```

The sample shows the seven required fields. Durations are in seconds and distances in metres. In exports with repeated headers, the reader selects `Elapsed Time5` and `Distance17` by column position. Uploading the original archive CSV directly through Catalog stores every column.

For later updates, supply a current [Strava OAuth token](https://developers.strava.com/docs/authentication/) with `activity:read` access through `STRAVA_ACCESS_TOKEN`. Activities marked **Only You** require `activity:read_all`.

```sh
python3 01-workout_analytics/deliver.py --profile workouts --days 7
```

After either upload, run the workspace job and refresh the dashboard.

</details>

<details>
<summary>Schedule daily updates</summary>

1. On the athlete's computer, schedule the `--days 7` command above to run daily. It needs a valid Databricks profile and a current Strava token. The script does not renew tokens.
2. In the Databricks job, choose **Add trigger → File arrival**. Enter `/Volumes/workouts_demo/bronze/landing/`, test the connection and save. Databricks now starts the job when a new file arrives.

The computer fetches the workouts. Databricks processes the uploaded files. Refresh the dashboard to see the results.

</details>

<details>
<summary>Query the weekly report in SQL Editor</summary>

```sql
SELECT * FROM workouts_demo.gold.weekly_training ORDER BY sport;
```

The view compares average weekly moving hours over four complete weeks with the preceding twelve. It excludes the week of the last workout, counts inactive weeks as zero and leaves periods with insufficient history blank.

</details>

<details>
<summary>Check code changes locally</summary>

`test_deliver.py` checks field selection, API pagination and retry filenames. `test_pipeline.py` runs the transformations, dashboard queries and exploration cells against local Spark views. Network calls and workspace services are simulated. Verify Delta writes, triggers and dashboard rendering in Databricks.

With Python 3.12 and JDK 17 or 21, run from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install pyspark==4.0.2 matplotlib==3.10.8
python -m unittest discover -s 01-workout_analytics -v
```

</details>
