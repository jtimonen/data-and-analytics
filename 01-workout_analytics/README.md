# Workout analytics

## 1. Summary

An example **Databricks** project, turning workout exports from *Strava* into training reports using a batch ETL pipeline. Uses the medallion architecture, separating data ingestion, validation and reporting. **Lakeflow Jobs** coordinates PySpark and Spark SQL notebooks, **Delta Lake** stores raw and validated records, and **Unity Catalog** controls access.

## 2. Data flow

*Strava* is an app for recording exercise. An archive supplies historical workouts as CSV. For subsequent updates, `deliver.py` can request recent workouts as JSON from the Strava API. The script runs on the athlete's computer and sends seven fields through the Databricks CLI, leaving routes and notes behind.

**The job runs on demand.** A delivery alone leaves the file in `/Volumes/workouts_demo/bronze/landing/`. With optional automation, a scheduler runs the sender and a separate file arrival trigger starts *Demo job*. Once started, the job runs all three notebooks in `pipeline/` in sequence.

| Automatic stage | Input and output |
| --- | --- |
| Bronze · `01_bronze_load_py.ipynb` | PySpark appends new rows to `bronze.activities_raw`. The sender hashes file contents so Bronze recognises retries by filename. |
| Silver · `02_silver_sql.ipynb` | `silver.activity_checks` records validation issues. Matching IDs and measurements collapse to one row in `silver.activities`. Conflicting valid records stop publication. |
| Gold · `03_gold_sql.ipynb` | Four SQL views summarise the validated runs, walks, rides and Nordic ski sessions. |

Even well-formed JSON can report more time moving than the workout lasted. Silver excludes these rows. It also normalises timestamps to UTC so a workout in both the archive and a later API response counts once.

**Reporting is separate.** A dashboard refresh queries `gold.summary_by_sport` and `gold.summary_by_month`. The heatmap pools calendar months across years. The read-only exploration notebook also queries `gold.longest_activities` and `gold.weekly_training`.

## 3. Setup and run

Use a Databricks workspace with Unity Catalog, serverless notebooks and a SQL warehouse. Open `data-and-analytics` as a workspace Git folder on `main`.

<details>
<summary>First-time setup in a new workspace</summary>

1. Run `setup/setup.ipynb` with permission to create the `workouts_demo` catalog, schemas and landing volume.
2. Create **Demo job** with three **Notebook → Workspace** tasks using the files above. Set Silver to depend on Bronze and Gold on Silver. Use serverless compute and one concurrent run.

</details>

**User flow**

1. Upload `sample/activities.csv` to **Catalog → workouts_demo → bronze → landing** in an empty test catalog, or send your own export as described below.
2. In **Jobs & Pipelines → Demo job → Tasks**, check that all three paths point into `01-workout_analytics/pipeline/`. Choose **Run now** and check **Runs** for three successful tasks.
3. Refresh the dashboard. For the first import, download `dashboard.lvdash.json` to your computer, choose **Dashboards → Import dashboard from file** and select a SQL warehouse.
4. To investigate a result, open `exploration.ipynb` on Python compute with Matplotlib and choose **Run all**. Compare landed files with Bronze batches, check repeated and rejected IDs, then inspect the charts and Gold views.

**Check the result.** After the sample CSV, upload `sample/activities.json` to the same volume and rerun the job and notebook. ID 101 should appear three times in Bronze and once in Silver. Silver should contain six workouts in total and flag ID 109 for invalid duration.

<details>
<summary>Send a personal archive or schedule API updates</summary>

Request an archive in **Strava → Settings → My Account** and extract `activities.csv`. The sample shows the seven required fields. Durations are in seconds and distances in metres. In exports with repeated headers, the reader selects `Elapsed Time5` and `Distance17` by column position. Direct uploads through Catalog store the whole file.

Use Python 3.12 and the Databricks CLI with write access to the volume. From the repository root, substitute your workspace URL and local file.

```sh
databricks auth login --host https://YOUR-WORKSPACE --profile workouts
python3 01-workout_analytics/deliver.py --profile workouts --file ../exports/activities.csv
```

For daily updates, schedule the following command on the sending computer. The seven-day overlap catches late uploads. Supply a current [Strava OAuth token](https://developers.strava.com/docs/authentication/) with `activity:read` access through `STRAVA_ACCESS_TOKEN` and a valid Databricks profile. The script does not renew tokens.

```sh
python3 01-workout_analytics/deliver.py --profile workouts --days 7
```

In **Demo job → Add trigger → File arrival**, enter the landing volume path from section 2, test the connection and save.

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

## Dashboard and exploration notebook

| File | When to use it |
| --- | --- |
| `dashboard.lvdash.json` | Compare speed and climbing across sports and see which months are busiest. |
| `exploration.ipynb` | Investigate a missing workout, inspect unusual distances or compare recent training hours with a longer baseline. |

<details>
<summary>Dashboard preview</summary>

![Speed and elevation by sport, with a heatmap of workouts by calendar month](img/db.png)

`img/db.png` shows an example workspace. An elevation ratio of 0.01 means 10 metres of climbing per kilometre.

</details>

