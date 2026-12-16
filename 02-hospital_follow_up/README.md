# Hospital returns after discharge

**PySpark and Spark SQL** combine hospital admissions and emergency department visits to measure how often patients return within 30 days of going home. The repo demonstrates a situation where counting readmissions alone misses emergency visits that end without admission. Adding both totals counts some discharges twice.

The query runs where the tables are stored. Spark can distribute the joins across a cluster and return a small summary. The public example is small enough for **SQLite**, which checks every match with an independent query.

## 2. Data flow

The analysis starts with two tables in a Spark catalog. An analyst with access to both runs the query inside the data platform. The platform controls who can read the source records and the result. The job needs no patient files on the analyst's computer.

| Source table | What it records |
| --- | --- |
| `admissions` | One hospital stay per admission ID, including admission and discharge times and where the patient went next. |
| `edstays` | One emergency department visit (*päivystyskäynti* / *jourbesök*) per visit ID. A visit can have no admission ID. |

`run.py` checks for duplicate IDs, invalid times and visits linked to another patient's admission. `episodes.sql` then finds the first readmission (*uusi sairaalahoitojakso* / *återinskrivning*) within 30 days of each live discharge home, including home health care.

A patient can have several stays. The query matches visits by patient and time, starting just after discharge and ending at the next admission or 30 days, whichever comes first. An emergency visit at the time of readmission counts. A visit linked to the original stay does not.

Spark keeps one row per discharge during the calculation. The job writes a new table of counts by discharge destination, with separate columns for an emergency visit only, readmission only, both or neither.

**Public example.** The [MIMIC-IV sample](report/) contains deidentified records from one US hospital. Of 148 discharges home, 31 were followed by an emergency visit and 31 by a readmission. Only 23 had both. Returns to other hospitals may be missing.

![30-day outcomes for 148 discharges. Eight emergency visits only, eight readmissions only, 23 both and 109 neither recorded.](report/returns.png)

## 3. Setup and run

### Reproduce the public example

In a GitHub repository where you can run workflows, choose **Actions → Test data pipelines → Run workflow**. Download `hospital-returns` from the completed run for the counts and chart. This workflow accepts only the two public datasets.

The runner calls `demo.py` to fetch the public MIMIC-IV v2.2 files directly from PhysioNet, verify their SHA-256 checksums and register temporary Spark tables. The same analysis runs against those tables. Before `chart.py` draws the chart, the code in `sqlite/` independently checks each discharge, visit and elapsed time. Only `report/returns.csv` and `report/returns.png` are saved.

On pushes and pull requests, the workflow runs automatically and compares the new counts with the committed CSV.

<details>
<summary>Run the public example on your computer</summary>

Use Python 3.12 with SQLite 3.37 or newer, JDK 17 or 21 with `JAVA_HOME` set, and internet access. From the repository root, run

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 02-hospital_follow_up/requirements.txt
make extract
```

`make test` runs the repository's offline tests and also needs the dependencies in `03-time_series_forecasting/requirements.txt`. The hospital tests cover time boundaries, overlapping stays, invalid records, database migrations and the columns written to the result table.

</details>

### Run against existing MIMIC-IV tables

Use a Spark 4 environment connected to the catalog that holds both tables. Run from the repository root in that environment. Replace the names below with two readable tables from the same extract and a new table in a schema where you can create results.

```sh
spark-submit --files 02-hospital_follow_up/episodes.sql \
  02-hospital_follow_up/run.py \
  --admissions mimic.admissions --edstays mimic.edstays --output mimic.returns_22
```

Read the counts in the same environment with `SELECT * FROM mimic.returns_22`. For a new extract, use a fresh output name. The job refuses to overwrite a previous result. The public download and SQLite comparison run only in `demo.py`.
