# Workout analytics

## 1. Technologies and skills

This **Databricks** pipeline turns workout logs into a dashboard and a weekly training report. It uses the medallion architecture to separate ingestion, validation and reporting. **Delta Lake** stores the raw and validated records. **Unity Catalog** controls access to the files, tables and views.

In **Lakeflow Jobs**, `Demo job` runs one serverless notebook per layer. Bronze uses PySpark and the other two layers use Spark SQL. If validation fails in Silver, the job stops before Gold publishes new results.

| Layer | Notebook in `pipeline/` | Responsibility |
| --- | --- | --- |
| Bronze | `01_bronze_load_py` | Append new batches to Delta with the source filename. |
| Silver | `02_silver_sql` | Validate measurements and resolve duplicate records into one row per workout. |
| Gold | `03_gold_sql` | Publish views for sport averages, seasonality, longest workouts and changes in weekly training. |

## 2. Data flow

**Strava** is an app for recording workouts. An athlete can load their history from a CSV export and then fetch recent workouts as JSON from the app's API.

1. **Upload.** On the athlete's computer, `deliver.py` sends seven fields to `/Volumes/workouts_demo/bronze/landing/` through the Databricks CLI. It omits routes and notes. Bronze uses the filename to skip files it has already loaded.
2. **Reconcile.** The export and API can describe the same workout in different timestamp formats. Silver interprets CSV times as UTC and counts matching records once. If valid measurements disagree for the same ID, the job stops before replacing the previous report.
3. **Check quality.** Valid JSON can still report more time moving than the total workout duration. Silver flags these records in `silver.activity_checks` and excludes them from the report. The report covers running, walking, cycling and Nordic skiing.
4. **Analyse.** The dashboard shows speed, elevation gain per kilometre and activity by month. Gold also compares average weekly moving hours over four complete weeks with the preceding twelve. It excludes the week of the last eligible workout and counts inactive weeks as zero.

<details>
<summary>Dashboard preview</summary>

![Sport averages and seasonal activity](img/db.png)

</details>

## 3. Setup and run

<details>
<summary>First-time setup in a new Databricks workspace</summary>

1. Add this repository as a workspace Git folder. Run `01-workout_analytics/setup/setup.ipynb` once with permission to create the catalog, schemas and volume.
2. Create a job named **Demo job**. Use **Notebook → Workspace** and serverless compute for each task. Select the three notebooks from the table above. Set Silver to depend on Bronze and Gold on Silver.
3. Upload the first batch and run the job as above. Under **Dashboards → Import dashboard from file**, select `01-workout_analytics/dashboard.lvdash.json` and attach a SQL warehouse.

</details>

### Run the existing job

1. In Databricks, pull `main` in the `data-and-analytics` Git folder. In **Jobs & Pipelines → Demo job → Tasks**, check that each **Workspace** path selects the corresponding notebook under `01-workout_analytics/pipeline/`.
2. Check **Catalog → workouts_demo → bronze → landing** for your export. To load your own data, use the sender below. In an empty test catalog, you can upload `sample/activities.csv` directly.
3. Choose **Run now**. Under **Runs**, check that Bronze, Silver and Gold succeeded.
4. Refresh the dashboard. For the weekly comparison, run this query in **SQL Editor** with a SQL warehouse.

```sql
SELECT * FROM workouts_demo.gold.weekly_training ORDER BY sport;
```

### Receive new batches

The job currently runs on demand. For automatic runs, choose **Demo job → Add trigger → File arrival**. Enter the landing volume path above, test the connection and save. Keep one concurrent run. The trigger watches for new files, so the sender names each batch by its content hash.

For a first import, request a download from **Strava → Settings → My Account** and extract `activities.csv`. On the sending computer, install Python 3.12 and the Databricks CLI. From the repository root, sign in with write access to the volume and substitute your workspace URL and file path.

```sh
databricks auth login --host https://YOUR-WORKSPACE --profile workouts
python3 01-workout_analytics/deliver.py --profile workouts --file ../exports/activities.csv
```

For daily updates, schedule the following command on the sending computer. It requests seven days of activity to catch late uploads. The scheduler must supply a valid Databricks profile and a current [Strava OAuth token](https://developers.strava.com/docs/authentication/) in `STRAVA_ACCESS_TOKEN` with `activity:read` access. The script does not renew tokens.

```sh
python3 01-workout_analytics/deliver.py --profile workouts --days 7
```

<details>
<summary>Input formats and local tests</summary>

The files in `sample/` show the required fields. Use seconds for times and metres for distance and elevation. The CSV reader uses `Elapsed Time5` and `Distance17` when the export repeats header names. Uploading directly through Catalog stores the entire file.

To check a second delivery in a test catalog, upload `sample/activities.json` after the CSV. The two files share a workout. Silver should contain six workouts in total. Inspect any exclusions with this query.

```sql
SELECT source_file, activity_id, issue
FROM workouts_demo.silver.activity_checks
WHERE issue IS NOT NULL;
```

With Python 3.12 and Java 17 or 21, run from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install pyspark==4.0.2
python -m unittest discover -s 01-workout_analytics -v
```

Local tests use Spark temporary views and simulated network calls. Check Delta writes, triggers and dashboard rendering in Databricks.

</details>
