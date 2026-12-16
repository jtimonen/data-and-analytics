# Check the discharge matches with SQLite

`make extract` uses this independent query to verify the Spark result for every discharge in the public example. Both queries must identify the same first emergency visit and agree on the time to each event.

`schema.sql` indexes each patient's admissions and emergency department (ED) visits by time. A visit can have no admission ID. If it has one, a foreign key requires that admission to belong to the same patient. `returns.sql` searches these indexes for the next admission and the first qualifying ED visit.

## Inspect the query plan

To run the SQLite check on its own, use Python 3.12 with SQLite 3.37 or newer. From the repository root, fetch only the public PhysioNet demo files into a temporary directory.

```sh
DIR=$(mktemp -d)
curl -fsSL https://physionet.org/files/mimic-iv-demo/2.2/hosp/admissions.csv.gz -o "$DIR/admissions.csv.gz"
curl -fsSL https://physionet.org/files/mimic-iv-ed-demo/2.2/ed/edstays.csv.gz -o "$DIR/edstays.csv.gz"
python3 02-hospital_follow_up/sqlite/run.py --input-dir "$DIR" --explain
python3 02-hospital_follow_up/sqlite/run.py --input-dir "$DIR" --save-db "$DIR/returns.sqlite"
```

Look for `admission_times` and `ed_times` in the plan. The second command prints totals and saves a database for the migration below. Omit `--save-db` to keep the database in memory.

## Add arrival transport

The original query needs only identifiers and timestamps from the ED table. To study how patients arrived, `migrate.py` adds a nullable `arrival_transport` column and fills it from the same extract.

```sh
python3 02-hospital_follow_up/sqlite/migrate.py --database "$DIR/returns.sqlite" --input-dir "$DIR"
sqlite3 -readonly "$DIR/returns.sqlite" 'SELECT arrival_transport, count(*) FROM edstays GROUP BY arrival_transport'
```

If stay IDs, patient links or arrival times differ, the transaction rolls back. Repeating the migration leaves an upgraded database unchanged. `test_returns.py` checks that the original queries and inserts still work.
