# Linking hospital stays and visits with PySpark and Spark SQL

The pipeline starts with 7,060 fictional hospital stays and a separate set of outpatient appointments. It produces one row per eligible discharge. Of **6,000 discharges home, 4,140 (69%)** had a completed visit in the same specialty within 30 days and before the next admission.

## How a readmission changes the result

Patient P0099 went home on 16 January, returned to hospital on 23 January and attended an outpatient visit on 27 January. The visit was only 11 days after discharge, but the new admission had already closed the follow-up window on day 7. The discharge stays in the count with an empty visit field.

Here are four rows from the Parquet output. Days are measured from discharge. A dash means no qualifying event was recorded in the window.

| Patient | Stay | Discharge month | Days in hospital | Next admission | First qualifying visit |
| --- | --- | --- | ---: | ---: | ---: |
| P0082 | E0082 | Jan 2025 | 3 | — | — |
| P0082 | E3082 | Apr 2025 | 3 | — | Day 17 |
| P0099 | E0099 | Jan 2025 | 4 | Day 7 | — |
| P0099 | E3099 | Apr 2025 | 4 | Day 7 | — |

Each patient has two eligible stays. Only the April stay for P0082 contributes to the numerator. The tests compare all fields for these stays with the output of an independent SQLite query.

## From 7,060 stays to 6,000 discharges

1. **Order admissions.** In `episodes.sql`, the window function `LEAD` finds each patient’s next admission. This happens before excluding the 60 stays that end in transfer. Otherwise the query would miss both readmissions for P0099.
2. **Require 30 days of observation.** The data cover January through 30 July 2025. A discharge on 30 June qualifies. The 1,000 July discharges have incomplete follow-up, even when a visit is already visible.
3. **Match visits.** A left join keeps every eligible discharge. It matches completed visits for the same patient and specialty on days 1–30, strictly before readmission. The data contain dates only, so the order of events on a readmission day is unknown.
4. **Count each discharge once.** The earliest matching visit supplies the visit day. Multiple visits count once, and a discharge without a match still contributes to the denominator.

The 6,000 eligible discharges belong to 5,700 patients. A further admission occurred within 30 days of 60 discharges. The generator in `synthetic.py` deliberately varies specialty volumes and visit timing to test the calculation.

## Two outputs

| Output | Contents |
| --- | --- |
| `02_pyspark/output/episodes/` | 6,000 Parquet rows with patient and stay IDs, discharge month, specialty, length of stay and days to readmission and first qualifying visit. |
| `02_pyspark/report/follow_up.csv` | 12 rows, one per month and specialty, with counts of eligible discharges and discharges followed by a visit. |

PySpark removes exact duplicates and stops on conflicting stay IDs, invalid dates or unknown appointment statuses. The export tests check that extra columns and hidden field metadata cannot replace the previous Parquet extract. The CSV writer rejects patient-level columns.

## Run locally

Use Python 3.12 and a full JDK 17 or 21 with `JAVA_HOME` set. Spark runs on two local threads. No subscription, cluster or Databricks account is needed.

From the repository root on macOS or Linux, run

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 02_pyspark/requirements.txt
python 02_pyspark/run.py
python -m unittest discover -s 02_pyspark -v
```

The script replaces the local Parquet extract and regenerates the CSV. It prints 5,700 people, 6,000 discharges and 4,140 discharges with a visit.

### Reproduce the continuous integration checks

With the same environment active, install the Azure dependencies to include the storage tests. GitHub Actions runs these checks on pushes and pull requests and verifies that the regenerated CSV matches the committed report.

```sh
python -m pip install -r 04_azure/requirements.txt
make test
make extract
git diff --exit-code -- 02_pyspark/report/follow_up.csv
```
