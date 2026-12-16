# Follow-up after hospital discharge

## 1. Technologies and skills

**PySpark and Spark SQL** link hospital stays to outpatient visits to measure 30-day follow-up. A patient can have several stays and visits, so the query uses a window function and a date range join to count each eligible discharge once.

The local pipeline saves one row per eligible discharge in **Parquet**. The Databricks notebook publishes monthly counts to **Delta Lake**. Tests compare Spark results with an independent **SQLite** query for selected patient histories. **R** plots the observed rate alongside a rate standardised for specialty mix.

## 2. Data flow

1. **Export the records.** Export stays from the admissions system and visits from the appointment system as two CSVs. Both need shared person and specialty codes. Supply the last date covered by both systems so late reporting cannot be mistaken for missed visits.
2. **Match events.** `episodes.sql` finds the first completed visit in the same specialty on days 1–30 after discharge home. A new admission closes the window early. Discharges without a visit stay in the denominator. The report excludes discharges less than 30 days before the coverage date because a visit might still occur.
3. **Compare months.** `run.py` counts eligible discharges and those with a visit. A shift toward specialties with lower follow-up rates can make the overall rate fall even when each specialty improves. `trend.sql` and `follow_up.R` also calculate the rate with the first month's specialty mix held fixed.

<details>
<summary>Report preview</summary>

![Observed and standardised follow-up rates by discharge month](report/follow_up.png)

In the synthetic data, the observed rate falls from 74% to 64%. Holding the specialty mix fixed, the rate rises from 74% to 79%.

</details>

## 3. Setup and run

### Run locally

Use Python 3.12 and JDK 17 or 21 with `JAVA_HOME` set. Spark runs on your computer without a subscription. For the chart, install R and the two packages below. Run from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 02-hospital_follow_up/requirements.txt
Rscript -e 'install.packages(c("ggplot2", "ragg"), repos="https://cloud.r-project.org")'
```

With no arguments, Spark generates synthetic records, writes Parquet to `02-hospital_follow_up/output/episodes/` and saves monthly counts in `02-hospital_follow_up/report/`. The second command produces the chart and rates.

```sh
python 02-hospital_follow_up/run.py
Rscript 02-hospital_follow_up/follow_up.R 02-hospital_follow_up/report/follow_up.csv ../rates.png > ../rates.csv
```

### Run with new exports

Place both complete UTF-8 exports in `../incoming/` with the following headers in order. Use YYYY-MM-DD dates, `home` or `transfer` for destination and `completed` or `cancelled` for status.

| File | Header |
| --- | --- |
| `stays.csv` | `person_id,episode_id,specialty,admitted_on,discharged_on,destination` |
| `visits.csv` | `person_id,specialty,visited_on,status` |

For each refresh, set the coverage date and choose a new output directory. Keep source records and the person-level Parquet files in restricted storage outside Git.

```sh
python 02-hospital_follow_up/run.py --input-dir ../incoming --observed-through 2026-06-30 --output-dir ../results
Rscript 02-hospital_follow_up/follow_up.R ../results/follow_up.csv ../results/rates.png > ../results/rates.csv
```

<details>
<summary>Export the files from the SQLite database</summary>

For a database matching `sqlite/schema.sql`, the SQLite CLI can export both tables in one read transaction. Use a fresh input directory.

```sh
mkdir -m 700 ../incoming && sqlite3 -readonly -bail ../clinic.sqlite <<'SQL'
.mode csv
.headers on
BEGIN;
.once ../incoming/stays.csv
SELECT person_id, episode_id, specialty, admitted_on, discharged_on, destination FROM stays;
.once ../incoming/visits.csv
SELECT person_id, specialty, visited_on, status FROM visits;
COMMIT;
SQL
```

</details>

### Run in Databricks

1. In a workspace with Unity Catalog, upload the same two CSVs together to a restricted volume directory for this reporting date. Use synthetic data for a personal workspace.
2. Open `02-hospital_follow_up/refresh.py` from the workspace Git folder. Keep `run.py` and the SQL files beside it. Run the first code cell to create the input widgets.
3. Set `input_dir` to the directory under `/Volumes/`, `observed_through` to the coverage date and `report_schema` to a writable `catalog.schema`.
4. Run the remaining cells. The notebook replaces `follow_up_monthly` in that schema and displays both rates. If no discharge is eligible, it leaves the previous report intact.
