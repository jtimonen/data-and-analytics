# Relational databases and SQL

## 1. Technologies and skills

**SQLite** checks the hospital follow-up results independently of Spark. The code covers primary and foreign keys, date constraints, indexing, query plans and a backward-compatible schema migration.

## 2. Data flow

An application writes admissions and appointments into separate tables. `schema.sql` links them through people and specialties. That allows a patient to have multiple visits without duplicating a hospital stay.

`run.py` opens a database read-only and runs `follow_up.sql`. The query orders stays by admission date, then looks up the earliest completed visit before readmission. A partial index restricts that lookup to completed visits. Each eligible discharge produces one CSV row, even when there is no visit.

`migrate.py` adds an optional field distinguishing remote and in-person visits. The new `completed_by_modality` view labels older records as unknown. Inserts naming the original columns still work. A failed foreign-key check rolls back the migration.

## 3. Setup and run

**User flow**

Use Python 3 with SQLite 3.37 or newer. From the repository root, run the report, inspect its query plan and check that the migration preserves the results. Each command creates the tables and indexes from `schema.sql` and loads two fictional patient histories from `sample.sql` into a temporary database.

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
