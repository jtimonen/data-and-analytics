# Data science, analytics and data engineering

These projects use Python, PySpark and SQL to turn incoming data into dashboards, reports and forecasts. The healthcare examples use synthetic hospital records and public statistics from Finland.

| Folder | Focus | Key technologies |
| --- | --- | --- |
| `01-workout_analytics` | Lakehouse ETL and dashboards | Databricks, Lakeflow Jobs, Delta Lake |
| `02-hospital_follow_up` | Clinical record linkage and rate standardisation | Spark SQL, SQLite, Parquet |
| `03-time_series_forecasting` | Data versioning and forecast validation | Azure Blob Storage, Spark MLlib |

Each project README explains the technology, traces the data flow and walks through a run.

<details>
<summary>Repository checks</summary>

The `Makefile` runs the local test suites and rebuilds the synthetic hospital report. On pushes and pull requests, `.github/workflows/test.yml` runs both checks and verifies that the regenerated counts match the published CSV. `.gitignore` keeps local environments, Spark files and the generated hospital extract out of Git.

</details>
