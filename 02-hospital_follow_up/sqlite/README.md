# Check discharge matches with SQLite

`follow_up.sql` implements the same matching rules as Spark's `episodes.sql`. The pipeline tests compare the two queries on the same synthetic patient histories, one discharge at a time.

## Run the query

Use Python 3 with SQLite 3.37 or newer. From the repository root, run the query against a temporary database built from `schema.sql` and `sample.sql`.

```sh
python3 02-hospital_follow_up/sqlite/run.py
python3 02-hospital_follow_up/sqlite/run.py --explain
```

The first command prints one CSV row per eligible discharge. An empty `first_visit_day` means no visit qualified. The second prints the query plan so you can check how SQLite uses the index on completed visits.

To query an existing database matching `schema.sql`, supply the last date covered by both stays and visits. This command opens the database read-only and saves the matches to `../episodes.csv`.

```sh
python3 02-hospital_follow_up/sqlite/run.py --database ../clinic.sqlite --observed-through 2026-06-30 > ../episodes.csv
```

## Add remote and in-person visits

`migrate.py` adds an optional `modality` column to `visits`. The `completed_by_modality` view groups older visits under `unknown`. Existing inserts that name the original columns still work.

Run the migration on a temporary database to verify that `follow_up.sql` returns the same rows before and after the change.

```sh
python3 02-hospital_follow_up/sqlite/migrate.py
```

To upgrade an existing database **in place**, supply its path. A failed foreign-key check rolls back the migration. Rerunning it leaves a version 2 database unchanged.

```sh
python3 02-hospital_follow_up/sqlite/migrate.py --database ../clinic.sqlite
```

<details>
<summary>Test the matching rules and migration</summary>

```sh
python3 -m unittest discover -s 02-hospital_follow_up/sqlite -v
```

</details>
