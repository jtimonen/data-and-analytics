# Workout analytics

This **Databricks** pipeline combines historical and recent workouts from Strava, an exercise tracking app. Athletes can see how their mix of sports changes with the seasons and compare recent training hours with their usual workload.

The batch ETL pipeline follows a medallion architecture. **Lakeflow Jobs** runs the PySpark and Spark SQL notebooks, **Delta Lake** stores the raw and validated records, and **Unity Catalog** controls access.

## Data flow

The athlete downloads their Strava archive and runs `deliver.py` locally. The script reads `activities.csv` and uses the Databricks CLI to upload seven fields per workout to `/Volumes/workouts_demo/bronze/landing/`. Routes and notes stay on the athlete’s computer.

For updates, the same script fetches recent workouts from the Strava API and uploads those fields as JSON. A daily import can look back seven days to catch late uploads. That overlap means the same workout can appear in several files.

After each upload, the athlete starts the Lakeflow job in Databricks. The job runs the notebooks in `pipeline/` in order, stopping if a task fails.

| Layer | Notebook | Processing |
| --- | --- | --- |
| Bronze | `01_bronze_load_py.ipynb` | Appends rows from new files to `bronze.activities_raw`. Filenames derived from file contents let Bronze skip retries. |
| Silver | `02_silver_sql.ipynb` | Normalises timestamps to UTC, flags invalid rows in `silver.activity_checks` and keeps one valid row per workout in `silver.activities`. |
| Gold | `03_gold_sql.ipynb` | Builds SQL views for sport averages, monthly counts, the 100 longest workouts by moving time and changes in weekly training. |

Even a well-formed JSON can technically have a problem such as reporting more time moving than a workout lasted. Silver excludes those records. If two otherwise valid records for the same ID disagree, neither source tells us which measurement is newer. The job stops and preserves the last successful report.

### Dashboard and exploration notebook

The dashboard compares average speed and elevation gain relative to distance across running, walking, cycling and Nordic skiing. Its heatmap groups workouts by calendar month across all years.

`exploration.ipynb` lets you manually inspect data and debug the pipeline at each stage. If a workout is missing from a Gold report, you can check whether Bronze loaded its source file and whether Silver excluded the record.

<details>
<summary>Dashboard preview</summary>

![Speed and elevation by sport, with a heatmap of workouts by calendar month](img/db.png)

An elevation ratio of 0.01 means 10 metres of climbing per kilometre.

</details>

## Workspace setup

Configure the Lakeflow job once in a Databricks workspace with Unity Catalog, serverless compute and a SQL warehouse.

1. Open `data-and-analytics` as a Databricks Git folder on `main`.
2. Run `01-workout_analytics/setup/setup.ipynb` to create the `workouts_demo` catalog, schemas and landing volume.
3. In **Jobs & Pipelines**, create a job or open the existing one. Under **Tasks**, select the three notebooks above from `01-workout_analytics/pipeline/`. Use **Workspace** as the source and **Serverless** compute.
4. Make Silver depend on Bronze and Gold on Silver. Limit the job to one concurrent run.

## User flow

### Import your workout history

Request an archive in **Strava → Settings → My Account** and extract `activities.csv`. On your computer, install Python 3.12 and the Databricks CLI. Use an account with write access to the volume. From the repository root, substitute your workspace URL and CSV path.

```sh
databricks auth login --host https://YOUR-WORKSPACE --profile workouts
python3 01-workout_analytics/deliver.py --profile workouts --file ../exports/activities.csv
```

If the export has repeated column names, the script selects elapsed time in seconds and distance in metres by column position. These appear as `Elapsed Time5` and `Distance17` in the uploaded CSV.

### Run the job and view the results

1. In **Jobs & Pipelines**, open the job, select **Run now** and check **Runs** for three successful tasks.
2. The first time, download `dashboard.lvdash.json` to your computer, choose **Dashboards → Import dashboard from file** and select a SQL warehouse. On subsequent runs, refresh the dashboard.
3. To inspect the data, open `exploration.ipynb` on Python compute with Matplotlib. Run cells individually to investigate a specific stage or select **Run all** to review the full pipeline and weekly report.

### Add recent workouts

Set the `STRAVA_ACCESS_TOKEN` environment variable to a current [Strava OAuth token](https://developers.strava.com/docs/authentication/) with `activity:read` access. Activities marked **Only You** require `activity:read_all`.

```sh
python3 01-workout_analytics/deliver.py --profile workouts --days 7
```

After each new upload, run the same job and refresh the dashboard.

<details>
<summary>Schedule daily updates</summary>

1. On the athlete's computer, schedule the `--days 7` command above to run daily. It needs a valid Databricks profile and a current Strava token. The script does not renew tokens.
2. In the Databricks job, choose **Add trigger → File arrival**. Enter `/Volumes/workouts_demo/bronze/landing/`, test the connection and save. Databricks now starts the job when a new file arrives.

</details>

<details>
<summary>Try both imports without a Strava account</summary>

Use an empty test catalog because the job combines all uploads. The files in `sample/` simulate an archive and a later API response.

1. Upload `sample/activities.csv` through **Catalog → workouts_demo → bronze → landing**. Run the job and exploration notebook. Silver should contain five workouts.
2. Upload `sample/activities.json` to the same volume and rerun both. Silver should now contain six workouts. ID 101 appears three times in Bronze and once in Silver. The notebook shows why Silver rejected ID 109.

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

With Python 3.12 and `JAVA_HOME` pointing to JDK 17 or 21, run from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install pyspark==4.0.2 matplotlib==3.10.8
python -m unittest discover -s 01-workout_analytics -v
```

</details>
