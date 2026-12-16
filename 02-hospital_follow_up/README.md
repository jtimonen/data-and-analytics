# Follow-up after hospital discharge

## 1. Technologies and skills

**PySpark and Spark SQL** match each patient's hospital stays with their appointments. The report measures how often patients return to the same specialty for a visit within 30 days of going home, before any new hospital admission.

An **outpatient visit** (*avohoitokäynti* / *öppenvårdsbesök*) means receiving care without being admitted to a ward. The records show that a visit took place. They cannot establish whether it was planned as follow-up care.

The `sqlite/` project uses an independent query to check individual histories. It also shows how to add a visit field without breaking existing reports. The `report/` folder shows how to reproduce the chart from counts alone.

## 2. Data flow

**Each run processes a complete snapshot.** The admissions and appointment systems supply separate CSVs with shared person and specialty codes. A local command or a Databricks notebook starts the refresh. Neither polls the source systems.

| Component | Input and output |
| --- | --- |
| `run.py` | Validates both exports. With no arguments it uses `synthetic.py` to generate fictional records in Spark. |
| `episodes.sql` | A window function finds the next admission. A date range join finds the patient's first completed visit in the same specialty on days 1–30 after discharge and before that admission. |
| `trend.sql` | Converts counts by month and specialty into observed rates and rates standardised to the first month's specialty mix. |

The report includes a stay only if the patient went home and both systems have 30 more days of records. Each stay counts once, even if several visits follow. The **follow-up rate** is the percentage of these stays followed by a qualifying visit. The standardised rate shows how it would change if each specialty's share of discharges stayed fixed.

Locally, `run.py` saves one **Parquet** row per eligible discharge, including stays with no visit, and writes monthly counts and rates. `chart.py` plots those rates with Matplotlib. On **Databricks**, `refresh.py` publishes monthly counts to **Delta Lake** and displays the rates.

<details>
<summary>Report preview</summary>

![Observed and standardised follow-up rates by discharge month](report/follow_up.png)

In the synthetic data, the observed rate falls from 74% to 64%. Holding the specialty mix fixed, the rate rises from 74% to 79%.

</details>

## 3. Setup and run

**User flow**

1. Choose a local run or the Databricks notebook. For a first local run, the bundled generator supplies the data.
2. For a reporting run, supply both exports and the last date covered by both systems.
3. Compare the observed and standardised rates. To investigate a discrepancy, check the specialty counts and, where authorised, the matched discharge records.

**Local setup**

Use Python 3.12 and JDK 17 or 21 with `JAVA_HOME` set. Spark runs on your computer without a subscription. From the repository root, install the Spark and plotting dependencies in `requirements.txt` and run the synthetic example.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 02-hospital_follow_up/requirements.txt
python 02-hospital_follow_up/run.py
```

With no arguments, the script generates synthetic records. Inside `02-hospital_follow_up/`, it writes the Parquet extract and `rates.csv` to `output/` and the monthly counts and chart to `report/`.

**Run with new exports**

Place both complete UTF-8 exports in `../incoming/` with the following headers in order. Use YYYY-MM-DD dates, `home` or `transfer` for destination and `completed` or `cancelled` for status.

| File | Header |
| --- | --- |
| `stays.csv` | `person_id,episode_id,specialty,admitted_on,discharged_on,destination` |
| `visits.csv` | `person_id,specialty,visited_on,status` |

For each refresh, set the coverage date and choose a new output directory. Keep source records and the person-level Parquet files in restricted storage outside Git.

```sh
python 02-hospital_follow_up/run.py --input-dir ../incoming --observed-through 2026-06-30 --output-dir ../results
```

The new directory contains `episodes/` (Parquet), `follow_up.csv` (counts by specialty), `rates.csv` (monthly rates) and `rates.png`. To regenerate the chart from counts alone, see `report/`.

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
<summary>Run in Databricks</summary>

1. In a workspace with Unity Catalog, upload the same two CSVs together to a restricted volume directory for this reporting date. Use synthetic data for a personal workspace.
2. Open `02-hospital_follow_up/refresh.py` from the workspace Git folder. Keep `run.py` and the SQL files beside it. Run the first code cell to create the input widgets.
3. Set `input_dir` to the directory under `/Volumes/`, `observed_through` to the coverage date and `report_schema` to a writable `catalog.schema`.
4. Run the remaining cells. The notebook replaces `follow_up_monthly` in that schema and displays both rates. If no discharge is eligible, it leaves the previous report intact.

</details>

<details>
<summary>Check code changes locally</summary>

`test_pipeline.py` checks matching rules, input validation, saved files and agreement with SQLite. `test_trend.py` checks specialty weights and months with a missing specialty.

```sh
python -m unittest discover -s 02-hospital_follow_up -v
```

</details>
