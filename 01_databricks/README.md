# Strava training analysis in Databricks

Refresh a Delta Lake pipeline from a Strava export. The dashboard compares speed, elevation gain and seasonality by sport. A SQL view compares your last four complete weeks of training with the preceding twelve.

## If you already have the Strava tables

Run `pipeline/04_training.sql` once in the Databricks SQL editor. It creates or replaces the `weekly_training` view over the existing Bronze and Silver tables. Then run

```sql
SELECT * FROM workouts_demo.gold.weekly_training ORDER BY sport;
```

The view reports average weekly moving hours and percentage change by sport. Weeks start on Monday. It excludes the week containing the latest activity and counts inactive weeks as zero. Incomplete periods and changes from a zero baseline return `NULL`.

## Set up the medallion pipeline

| File | Purpose |
| --- | --- |
| `01_bronze_load_py.ipynb` | Read the CSV with PySpark, validate headers and load the raw Delta table. |
| `02_silver_sql.ipynb` | Remove duplicates, reject conflicting IDs and calculate speed and elevation gain per kilometre. |
| `03_gold_sql.ipynb` | Build SQL views for sport averages, calendar months and the 100 longest activities. |
| `04_training.sql` | Calculate weekly training volume relative to the preceding period. |

1. Open this folder in Databricks and run `setup/setup.ipynb` once. Reserve the `workouts_demo` catalog for this job. Each refresh overwrites the two activity tables.
2. Upload your Strava export or `sample/activities.csv` to `/Volumes/workouts_demo/bronze/landing/activities.csv`. Keep personal exports outside Git.
3. Run notebooks 01–03 in `pipeline/` in order, manually or as dependent Lakeflow Jobs tasks. Run the training SQL above.
4. Import `dashboard.lvdash.json` from Dashboards and select a SQL warehouse. The weekly comparison is a separate SQL result.

To refresh, replace the CSV and rerun notebooks 01–03. Check the headers against the sample, especially `Elapsed Time5` (seconds) and `Distance17` (metres). If your job uses paths from this repository, point its tasks at the notebooks here after moving the folder.

<details>
<summary>Dashboard and Lakeflow job</summary>

![Sport averages and seasonal activity from a full export](img/db.png)

![Lakeflow job with the three dependent notebooks](img/job.png)

</details>

<details>
<summary>Local checks</summary>

Run `python test_pipeline.py` from this folder with PySpark 4 and Java 17 or 21. Local Spark uses temporary views to check the CSV reader, transformation SQL, dashboard queries and training comparison. Check Unity Catalog permissions, Delta writes and dashboard rendering in Databricks.

</details>
