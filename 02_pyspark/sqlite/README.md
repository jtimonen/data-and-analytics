# Relational databases and SQL

The SQLite query provides an independent check on the Spark output. It can also export the same report directly from an existing SQLite database.

| SQL file | What it does |
| --- | --- |
| `schema.sql` | Creates the tables, enforces relationships with foreign keys and indexes the columns used for date lookups. |
| `sample.sql` | Loads synthetic records so you can run the query in an empty database. |
| `follow_up.sql` | Uses `LEAD` to find the next admission and `MIN` to find the first matching visit. Keeps one row per eligible discharge, even when no visit matches. |

## Run with Python and SQLite

From the repository root, use Python 3 with SQLite 3.37 or newer. No packages or database server are required.

```sh
python3 02_pyspark/sqlite/run.py            # Export the query result as CSV
python3 02_pyspark/sqlite/run.py --explain  # Inspect the query plan and index use
```

## Query an existing database

For a database matching `schema.sql`, supply the last date covered by the source records. The query opens the database read-only and excludes discharges with fewer than 30 days of observation.

```sh
python3 02_pyspark/sqlite/run.py --database ../clinic.sqlite --observed-through 2026-06-30 > ../episodes.csv
```

## Backward-compatible schema migration

`migrate.py` adds an optional `modality` column and a `completed_by_modality` view for monthly counts of remote and in-person visits. Existing rows keep their values. Inserts that name the original columns still work, and the view counts missing modalities as unknown.

```sh
python3 02_pyspark/sqlite/migrate.py  # Check the sample report before and after the change
python3 02_pyspark/sqlite/migrate.py --database ../clinic.sqlite  # Upgrade a file in place
```

The migration runs in one transaction. A failed foreign-key check rolls back the change. Rerunning the migration leaves an upgraded database unchanged.
