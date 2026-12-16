# Relational databases and SQL

## 1. Technologies and skills

**SQLite** independently matches each eligible discharge to the first qualifying outpatient visit. The resulting CSV lets you check Spark's matches one discharge at a time. The code covers primary and foreign keys, date constraints, indexing, query plans and a backward-compatible schema migration.

## 2. Data flow

An application writes admissions and appointments into separate tables. `schema.sql` links them through people and specialties. That allows a patient to have multiple visits without duplicating a hospital stay.

`run.py` opens an existing database read-only and runs `follow_up.sql`. The query orders stays by admission date, then finds the first completed visit in the same specialty on days 1–30 after discharge and before readmission. A partial index restricts the lookup to completed visits. The CSV has one row per eligible discharge, with an empty `first_visit_day` if no visit qualifies.

`migrate.py` adds an optional field distinguishing remote and in-person visits. The new `completed_by_modality` view labels older records as unknown. Inserts naming the original columns still work. A failed foreign-key check rolls back the migration.

## 3. Setup and run

Use Python 3 with SQLite 3.37 or newer. From the repository root, print the matched discharges as CSV, inspect the query plan and verify that the migration preserves every row returned by `follow_up.sql`. Each command creates a temporary database from `schema.sql` and `sample.sql`.

```sh
python3 02-hospital_follow_up/sqlite/run.py
python3 02-hospital_follow_up/sqlite/run.py --explain
python3 02-hospital_follow_up/sqlite/migrate.py
```

To query an existing file matching the schema, supply the last date covered by both tables. Rerun after new records arrive and advance the date as coverage grows.

```sh
python3 02-hospital_follow_up/sqlite/run.py --database ../clinic.sqlite --observed-through 2026-06-30 > ../episodes.csv
```

To apply the optional upgrade **in place**, use the following command. Rerunning it leaves a version 2 database unchanged.

```sh
python3 02-hospital_follow_up/sqlite/migrate.py --database ../clinic.sqlite
```

<details>
<summary>Check code changes locally</summary>

`test_follow_up.py` checks visit timing, constraints and failed imports. `test_migration.py` verifies that old and new inserts work after the upgrade and that a failed migration rolls back.

```sh
python3 -m unittest discover -s 02-hospital_follow_up/sqlite -v
```

</details>
