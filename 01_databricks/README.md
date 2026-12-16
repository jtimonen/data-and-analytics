# Strava training analysis in Databricks

Turn a Strava export into a dashboard of speed, elevation gain and seasonal activity. The training report compares average weekly moving hours over four complete weeks with the preceding twelve.

## Run the pipeline

Use a dedicated `workouts_demo` catalog. Each refresh replaces the Bronze and Silver activity tables. The training view in step 4 reads these tables without reloading the export.

1. Open `01_databricks` in a Databricks workspace with Unity Catalog. Run `setup/setup.ipynb` to create the `workouts_demo` catalog, schemas and landing volume.
2. Upload your export or `sample/activities.csv` to `/Volumes/workouts_demo/bronze/landing/activities.csv`. Keep personal exports outside Git.
3. Run notebooks 01–03 in `pipeline/` in order. To automate this, create a Lakeflow Job with three dependent notebook tasks.
4. Run `pipeline/04_training.sql` in the SQL editor to create the training view. Import `dashboard.lvdash.json` from Dashboards and select a SQL warehouse.

To refresh, replace the CSV and rerun notebooks 01–03. Check the headers against the sample, especially `Elapsed Time5` (seconds) and `Distance17` (metres).

## Medallion architecture

| File | Purpose |
| --- | --- |
| `01_bronze_load_py.ipynb` | Read the CSV with PySpark, validate headers and load the raw Delta table. |
| `02_silver_sql.ipynb` | Remove duplicates, reject conflicting IDs and calculate speed and elevation gain per kilometre. |
| `03_gold_sql.ipynb` | Build SQL views for sport averages, calendar months and the 100 longest activities. |
| `04_training.sql` | Compare weekly training volume by sport. |

## Check weekly training

```sql
SELECT * FROM workouts_demo.gold.weekly_training ORDER BY sport;
```

Weeks start on Monday. The view excludes the week containing the latest activity and counts inactive weeks as zero. Incomplete periods and percentage changes from a zero baseline return `NULL`.

<details>
<summary>Dashboard preview</summary>

![Sport averages and seasonal activity from a full export](img/db.png)

</details>

<details>
<summary>Local checks</summary>

Run `python test_pipeline.py` from this folder with PySpark 4 and Java 17 or 21. Local Spark uses temporary views to check the CSV reader, transformation SQL, dashboard queries and training comparison. Check Unity Catalog permissions, Delta writes and dashboard rendering in Databricks.

</details>
