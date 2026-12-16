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
python3 02_pyspark/sqlite/migrate.py        # Test a schema change on a temporary database
```

The migration adds a nullable column in a transaction. It checks that existing queries still return the same rows and that older clients can still insert records.

## Query an existing database

For a database matching `schema.sql`, supply the last date covered by the source records. The query opens the database read-only and excludes discharges with fewer than 30 days of observation.

```sh
python3 02_pyspark/sqlite/run.py --database ../clinic.sqlite --observed-through 2026-06-30 > ../episodes.csv
```
