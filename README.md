# Data science, analytics and data engineering

These projects use Python, PySpark and SQL to build a workout dashboard, measure follow-up after hospital discharge and forecast monthly time series. The healthcare examples use synthetic hospital records and public statistics from Finland.

## Contents

| Folder | Focus | Key technologies |
| --- | --- | --- |
| `01-workout_analytics` | Lakehouse ETL and dashboards | Databricks, Lakeflow Jobs, Delta Lake |
| `02-hospital_follow_up` | Clinical record linkage and rate standardisation | Spark SQL, SQLite, Parquet |
| `03-time_series_forecasting` | Data versioning and forecast validation | Azure Blob Storage, Spark MLlib |

Each project README explains the technology, traces the data flow and walks through a run.

## Repository checks

`make test` runs the test suites. `make extract` rebuilds the discharge records, monthly counts, rates and chart from synthetic data. On pushes and pull requests, `.github/workflows/test.yml` runs both commands and checks that the counts match the committed `follow_up.csv`. The `.gitignore` file keeps local environments, Spark files and the generated discharge records out of Git.

