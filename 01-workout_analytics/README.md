# Workout analytics

This **Databricks** pipeline analyzes workouts exported from Strava, an exercise tracking app. The batch ETL pipeline follows a medallion architecture. **Lakeflow Jobs** runs the PySpark and Spark SQL notebooks, **Delta Lake** stores the raw and validated records, and **Unity Catalog** controls access.

## Data flow

**The athlete starts each import manually** by running `deliver.py` on their computer. Both sources work for the first import and for later updates.

- **CSV export.** With `--file`, the script reads `activities.csv` from a Strava archive. This works without Strava API credentials.
- **Strava API.** With `--days 7`, the script fetches the past seven days of workouts as JSON. The number of days sets how far back to look. The script runs once and exits.

The script uses the Databricks CLI to upload seven fields per workout to `/Volumes/workouts_demo/bronze/landing/`. It leaves out routes and notes. Overlapping exports or API requests can include the same workout, so the pipeline checks for duplicates across files.

After each upload, the athlete clicks **Run now** in Databricks. The Lakeflow job runs the notebooks in `pipeline/` in order, stopping if a task fails.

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


</details>

## Workspace setup

Configure the Lakeflow job once in a Databricks workspace with Unity Catalog, serverless compute and a SQL warehouse.

1. Open `data-and-analytics` as a Databricks Git folder on `main`.
2. Run `01-workout_analytics/setup/setup.ipynb` to create the `workouts_demo` catalog, schemas and landing volume.
3. In **Jobs & Pipelines**, create a job or open the existing one. Under **Tasks**, select the three notebooks above from `01-workout_analytics/pipeline/`. Use **Workspace** as the source and **Serverless** compute.
4. Make Silver depend on Bronze and Gold on Silver. Limit the job to one concurrent run.

## User flow

### Send workouts to Databricks

Install Python 3.12 and the Databricks CLI on the computer running `deliver.py`. From the repository root, sign in with an account that can write to the landing volume. Substitute your workspace URL.

```sh
databricks auth login --host https://YOUR-WORKSPACE --profile workouts
```

Choose one of the following commands each time you import workouts.

<details>
<summary>Import a CSV export</summary>

Request an archive in **Strava → Settings → My Account** or use one you already have. Extract `activities.csv` and supply its path.

```sh
python3 01-workout_analytics/deliver.py --profile workouts --file ../exports/activities.csv
```

When the export has repeated column names, the script selects elapsed time in seconds and distance in metres by position. These appear as `Elapsed Time5` and `Distance17` in the uploaded CSV.

</details>

<details>
<summary>Fetch workouts from the Strava API</summary>

Set `STRAVA_ACCESS_TOKEN` to a current [Strava OAuth token](https://developers.strava.com/docs/authentication/) with `activity:read` access. Private activities marked **Only You** require `activity:read_all`.

```sh
python3 01-workout_analytics/deliver.py --profile workouts --days 7
```

For a year of history, use `--days 365`. For updates, choose enough days to cover the time since your previous import and any late uploads.

</details>

### Run the job and view the results

1. In **Jobs & Pipelines**, open the job, select **Run now** and check **Runs** for three successful tasks.
2. In the Databricks Git folder, open **01-workout_analytics → dashboard**. Select a SQL warehouse if prompted and refresh the dashboard.

For manual inspection or debugging, open **exploration** in the same folder and run the relevant notebook cells. The plots use Matplotlib.

<details>
<summary>Test delivery and reporting with the sample files</summary>

Use an empty `workouts_demo` test catalog to keep sample records separate from personal workouts. The CSV and JSON files in `sample/` overlap so you can check that the pipeline counts each workout once. Send both from the repository root using the Databricks profile above. No Strava token is needed.

```sh
python3 01-workout_analytics/deliver.py --profile workouts --file 01-workout_analytics/sample/activities.csv
python3 01-workout_analytics/deliver.py --profile workouts --file 01-workout_analytics/sample/activities.json
```

Run the same Lakeflow job and refresh the dashboard. In **exploration**, select **Run all**. Expect 11 rows in Bronze and six workouts in Silver. ID 101 appears three times in Bronze and counts once in Silver. ID 109 is excluded for an invalid duration.

</details>

<details>
<summary>Query the weekly report in SQL Editor</summary>

```sql
SELECT * FROM workouts_demo.gold.weekly_training ORDER BY sport;
```

The view compares average weekly moving hours over four complete weeks with the preceding twelve. It excludes the week of the last workout, counts inactive weeks as zero and leaves periods with insufficient history blank.

</details>
