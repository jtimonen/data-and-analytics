# A patient-level extract for follow-up research

A researcher wants to study the time from discharge to the first recorded outpatient visit. A service manager wants a monthly follow-up rate. Both need the same definition of an eligible discharge. The [Spark SQL query](episodes.sql) creates one row per eligible stay and keeps the person key so the researcher can identify repeated stays.

The [generator](synthetic.py) creates all records from scratch. No hospital, trial or client data are used.

## Run locally

Use Python 3.12 and a full JDK 17 or 21. Set `JAVA_HOME` to the JDK directory. [Apache Spark](https://spark.apache.org/docs/4.0.2/) runs on this computer with two local threads. It needs no subscription, cluster or Databricks account.

From the repository root on macOS or Linux, run

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r pyspark/requirements.txt
python pyspark/run.py
python -m unittest discover -s pyspark -v
```

The [runner](run.py) replaces its local Parquet output in `pyspark/output/episodes/` and regenerates [follow_up.csv](report/follow_up.csv). Only the 12 monthly summary rows are written to CSV. The [SQLite version](../relational/) lets you inspect individual records without installing Spark.

The [export tests](test_pipeline.py) inject an extra column and a hidden field annotation. Both writes fail before replacing the previous Parquet extract. A separate check rejects patient-level columns in the CSV.

## Cohort definition

1. **Order admissions.** Sequence all stays for each person with `LEAD`. A later stay ending in transfer can close an earlier follow-up window. Removing transfers first would miss that admission.
2. **Choose index stays.** Take discharges home from 1 January 2025 with 30 complete calendar days of source coverage through 30 July. June 30 qualifies. July 1 does not, even if a visit is already visible.
3. **Link encounters.** Require the same person and specialty, a completed outpatient visit on days 1–30 inclusive and a date strictly before the next admission. The date-only data cannot order events on the readmission day, so the query excludes that day.
4. **Preserve the denominator.** Keep visit conditions in the left join. Take the earliest matching day. A cancellation, a later visit or a missing appointment cannot remove a discharge. Each discharge counts at most once.
5. **Summarise.** Count all eligible stays and those with a non-null first visit. Keep both counts for [weighted reporting](../analysis/). A readmission closes the opportunity to observe a visit but the original discharge stays in the denominator.

### Example from the Parquet extract

| person_id | episode_id | discharge_month | specialty | stay_days | next_admission_day | first_visit_day |
| --- | --- | --- | --- | ---: | ---: | ---: |
| P0082 | E0082 | 2025-01 | cardiology | 3 | null | null |
| P0082 | E3082 | 2025-04 | cardiology | 3 | null | 17 |
| P0099 | E0099 | 2025-01 | cardiology | 4 | 7 | null |
| P0099 | E3099 | 2025-04 | cardiology | 4 | 7 | null |

[Inspect the source records](../relational/sample.sql) or run the [cross-check](test_pipeline.py). The IDs are fictional strings. Each `episode_id` identifies one stay, while `person_id` links stays. Month and specialty refer to discharge. The three day counts are integers. Length of stay is discharge date minus admission date. Day zero is discharge. A null admission day means no subsequent admission in days 0–30. A null visit day means no qualifying visit in the observed records. Care elsewhere may be invisible.

## Reconciliation and limitations

| Check | Expected |
| --- | ---: |
| Stay rows generated | 7,060 |
| Stays ending in transfer | 60 |
| July home discharges without a complete window | 1,000 |
| Eligible home discharges | 6,000 |
| Distinct people | 5,700 |
| Discharges with a subsequent admission within 30 days | 60 |
| Discharges with a qualifying visit | 4,140 (69%) |

The generator deliberately changes specialty volumes and visit timing. These numbers test the pipeline and illustrate a [composition effect](../analysis/). They say nothing about hospital performance.

Exact duplicate stays collapse before linkage. Conflicting episode IDs, missing stay fields and impossible stay dates stop the run. The input assumes hospital spells have already been formed from ward records and source systems share person identifiers and specialty codes.
