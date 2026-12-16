# Reporting with PySpark and Spark SQL

Turn separate hospital stay and appointment exports into a monthly follow-up report. Replacing the input files and rerunning the job updates the analysis.

| File | Purpose |
| --- | --- |
| `run.py` | Validate the two exports, remove duplicates and write a Parquet extract and monthly counts. |
| `episodes.sql` | Use a window function and a date range join to match the first eligible visit to each discharge. |
| `trend.sql` | Calculate observed and standardised monthly rates in Spark. |
| `follow_up.R` | Compare observed rates with rates adjusted for changes in the mix of specialties. |
| `sqlite/follow_up.sql` | Calculate the same result independently in SQLite for cross-checking. |
| `sqlite/migrate.py` | Add remote and in-person visit reporting while preserving existing records and queries. |

## Refresh in Databricks

1. Open `refresh.py` as a notebook in a Databricks Git folder with the adjacent Python and SQL files.
2. Upload the two CSV files to a restricted Unity Catalog volume. Set `input_dir` to the volume directory and `observed_through` to the coverage end date.
3. Set `report_schema` to an existing `catalog.schema` reserved for reporting. Run the notebook to replace `follow_up_monthly` with aggregate counts and display the trend.

## Run locally

From the repository root, use Python 3.12 and JDK 17 or 21 with `JAVA_HOME` set. Spark runs locally without a subscription.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 02_pyspark/requirements.txt
python 02_pyspark/run.py
```

With no arguments, the script generates synthetic records. For your own data, set the last date covered by the records and choose a new output directory.

```sh
python 02_pyspark/run.py --input-dir ../incoming --observed-through 2026-06-30 --output-dir ../results
Rscript 02_pyspark/follow_up.R ../results/follow_up.csv ../results/rates.png > ../results/rates.csv
```

The chart requires **ggplot2** and **ragg**. Keep individual records and Parquet output outside Git.

## Input files

Supply two UTF-8 CSVs with these headers in order. Use YYYY-MM-DD dates and consistent person and specialty codes.

| File | Header |
| --- | --- |
| `stays.csv` | `person_id,episode_id,specialty,admitted_on,discharged_on,destination` |
| `visits.csv` | `person_id,specialty,visited_on,status` |

Use `home` or `transfer` for destination and `completed` or `cancelled` for status. A visit counts once if it took place in the same specialty on days 1–30 after discharge and before readmission. The report excludes discharges with incomplete 30-day observation.
