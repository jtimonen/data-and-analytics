# Follow-up after hospital discharge

## 1. Technologies and skills

This project runs **PySpark and Spark SQL** locally to match hospital stays to outpatient visits and calculate 30-day follow-up rates by discharge month. The chart compares the observed rate with the rate we would see if each specialty's share of discharges stayed fixed.

An **outpatient visit** (*avohoitokäynti* / *öppenvårdsbesök*) means receiving care without being admitted to a ward. The records show that a visit took place. They cannot establish whether it was planned as follow-up care.

The main script is `02-hospital_follow_up/run.py`.

- `report/` contains the chart and monthly counts from the synthetic example. Open it to see the results without running Spark.
- `sqlite/` provides an optional way to check Spark's matches with a second SQL query and test a database migration.

## 2. Data flow

For each analysis, the analyst supplies two complete exports, `stays.csv` from the admissions system and `visits.csv` from the appointment system. Both files must use the same patient identifiers and specialty codes. Running `run.py` without arguments generates synthetic records instead.

| Component | Input and output |
| --- | --- |
| `run.py` | Reads the exports or calls `synthetic.py`, validates the records and runs the SQL queries. |
| `episodes.sql` | A window function finds the next admission. A date range join finds the patient's first completed visit in the same specialty on days 1–30 after discharge and before that admission. |
| `trend.sql` | Converts counts by month and specialty into observed rates and rates standardised to the first month's specialty mix. |

The calculation includes a stay only if the patient went home and both systems cover the next 30 days. The **follow-up rate** (*osuus kotiutuksista, joita seurasi avohoitokäynti* / *andel utskrivningar som följdes av ett öppenvårdsbesök*) is the percentage of these stays followed by at least one qualifying visit. Each stay counts once, even if several visits follow.

`run.py` saves one Parquet row per eligible discharge and writes monthly counts and rates to CSV. `chart.py` plots the two rates with Matplotlib.

<details>
<summary>Compare observed and standardised follow-up rates in the synthetic data</summary>

![Observed and standardised follow-up rates by discharge month](report/follow_up.png)

In the synthetic data, the observed rate falls from 74% to 64%. Holding the specialty mix fixed, the rate rises from 74% to 79%.

</details>

## 3. Setup and run

| Starting point | What to run | Where to look |
| --- | --- | --- |
| Synthetic data | `run.py` | Chart and counts in `report/`, rates and discharge records in `output/` |
| Stay and appointment exports | `run.py --input-dir` | Chart, rates, counts and discharge records in the chosen output directory |
| Monthly counts only | `run.py --counts` | `rates.csv` and `rates.png` without patient records. See `report/README.md`. |

**Local setup**

Use Python 3.12 and JDK 17 or 21 with `JAVA_HOME` set. Spark runs on your computer without a subscription. From the repository root, install the Spark and plotting dependencies in `requirements.txt` and run the synthetic example.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 02-hospital_follow_up/requirements.txt
python 02-hospital_follow_up/run.py
```

Open `report/follow_up.png` inside `02-hospital_follow_up/` to compare the two curves. Check `output/rates.csv` for exact percentages and `report/follow_up.csv` for counts by specialty.

**Run with new exports**

Place both complete UTF-8 exports in `../incoming/` with the following headers in order. Use YYYY-MM-DD dates, `home` or `transfer` for destination and `completed` or `cancelled` for status.

| File | Header |
| --- | --- |
| `stays.csv` | `person_id,episode_id,specialty,admitted_on,discharged_on,destination` |
| `visits.csv` | `person_id,specialty,visited_on,status` |

Set `--observed-through` to the last date covered by both exports and choose a new output directory for each run. Keep source records and the person-level Parquet files in restricted storage outside Git.

```sh
python 02-hospital_follow_up/run.py --input-dir ../incoming --observed-through 2026-06-30 --output-dir ../results
```

In `../results/`, `episodes/` contains one Parquet row per eligible discharge, including those without a visit. `follow_up.csv` groups the counts by month and specialty. If any discharges qualify, the script also writes `rates.csv` and plots the two monthly rates in `rates.png`.

<details>
<summary>Export the files from the SQLite database</summary>

For a database matching `sqlite/schema.sql`, the SQLite CLI can export both tables in one read transaction. The first row supplies the CSV header even when there are no visits. Use a fresh input directory.

```sh
mkdir -m 700 ../incoming && sqlite3 -readonly -bail ../clinic.sqlite <<'SQL'
.mode csv
.headers off
BEGIN;
.once ../incoming/stays.csv
SELECT 'person_id', 'episode_id', 'specialty', 'admitted_on', 'discharged_on', 'destination'
UNION ALL SELECT person_id, episode_id, specialty, admitted_on, discharged_on, destination FROM stays;
.once ../incoming/visits.csv
SELECT 'person_id', 'specialty', 'visited_on', 'status'
UNION ALL SELECT person_id, specialty, visited_on, status FROM visits;
COMMIT;
SQL
```

</details>

<details>
<summary>Optional – run the same queries in Databricks</summary>

If the exports are already in a Databricks workspace, `refresh.py` can run the same matching and rate calculations there. It writes monthly counts by specialty to a Delta table and displays the rates in the notebook.

1. In a workspace with Unity Catalog, upload both CSVs to a restricted volume directory for this snapshot. Use synthetic data for a personal workspace.
2. Open `02-hospital_follow_up/refresh.py` from the workspace Git folder. Keep `run.py` and the SQL files beside it. Run the first code cell to create the input widgets.
3. Set `input_dir` to the directory under `/Volumes/`, `observed_through` to the coverage date and `report_schema` to a writable `catalog.schema`.
4. Run the remaining cells. The notebook replaces `follow_up_monthly` in that schema and displays both rates. If no discharge qualifies, the table stays unchanged.

</details>

<details>
<summary>Check code changes locally</summary>

`test_pipeline.py` checks matching rules, input validation, saved files and agreement with SQLite. `test_trend.py` checks specialty weights and months with a missing specialty.

```sh
python -m unittest discover -s 02-hospital_follow_up -v
```

</details>
