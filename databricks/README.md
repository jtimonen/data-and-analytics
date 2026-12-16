# Batch ETL with Databricks and Delta Lake

This batch ETL pipeline uses the **medallion architecture** to separate raw data, cleaned records and reporting views. PySpark loads a Strava CSV into a Delta table. SQL then removes duplicate activities, calculates speed and elevation gain per kilometre, and builds views for a dashboard.

The dashboard below shows about 1,700 qualifying activities from an October 2025 export. The [sample CSV](sample/activities.csv) contains eight synthetic rows for testing the pipeline.

![Dashboard showing average speed and elevation gain by sport, plus a heatmap of activities by calendar month](img/db.png)

Cycling peaked in August, while March was busiest for Nordic skiing. Walking had the highest average elevation gain per kilometre, about 25 m/km. The heatmap pools all years by calendar month, so it shows seasonal patterns but cannot measure year-over-year changes.

## Run the job

Use a Databricks workspace with Unity Catalog and permission to create the demo catalog and its contents. Use a dedicated catalog because each full refresh overwrites the two demo tables and replaces the gold views.

1. Run [setup.ipynb](setup/setup.ipynb) to create the `workouts_demo` catalog, schemas and landing volume.
2. Upload [activities.csv](sample/activities.csv) to `/Volumes/workouts_demo/bronze/landing/activities.csv`.
3. Run the three notebooks below in order, either manually or as dependent Lakeflow Jobs tasks.
4. Import the [dashboard definition](dashboard.lvdash.json) into Databricks and select a SQL warehouse. The [exploration notebook](exploration.ipynb) also lets you inspect individual rows and plot the distributions.

| Stage | Responsibility | Output in `workouts_demo` |
| --- | --- | --- |
| [Ingestion (Bronze)](pipeline/01_bronze_load_py.ipynb) | Read quoted, multiline CSV fields as text, normalize headers and check required columns | `bronze.activities_raw` |
| [Cleaning (Silver)](pipeline/02_silver_sql.ipynb) | Select four sports, cast measurements, remove duplicates and calculate speed and elevation gain per distance | `silver.activities` |
| [Reporting (Gold)](pipeline/03_gold_sql.ipynb) | Summarize activities by sport and month, rank the top 100 by moving time | `gold.summary_by_sport`, `gold.summary_by_month`, `gold.longest_activities` |

![Lakeflow job with the Bronze, Silver and Gold tasks in sequence](img/job.png)

## Check the result

The sample should produce **8 bronze rows and 5 silver activities**. ID 101 occurs twice, 106 is a swim and 107 lacks elevation gain. Silver also excludes rows with missing IDs. Conflicting measurements for a retained ID stop the job so the source can be checked.

```sql
SELECT sport, activities, avg_speed_kmh
FROM workouts_demo.gold.summary_by_sport
WHERE sport = 'Run';
```

Expect two runs and **11.00 km/h**. Each run contributes equally to the mean of 10 and 12 km/h. Dividing the combined distance by the combined moving time would give 11.33 km/h, which gives longer runs more weight. A nonpositive moving time leaves speed null and excludes that speed from the average.

For another export, check the header and units before running. The pipeline expects the sample’s column names, including `Elapsed Time5` (seconds) and `Distance17` (metres). Dates use English month abbreviations such as `1 Feb 2025, 09:00:00`. Keep personal exports outside this repository.
