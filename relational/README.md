# Which visit belongs to which hospital stay?

Two fictional people in the [PySpark dataset](../pyspark/synthetic.py) account for eight stays and eleven appointments. Both have a completed visit in July. **Neither July discharge belongs in the report.** At the 30 July cutoff, neither has a full 30 days of observation. Counting early successes while excluding people still waiting would bias the rate.

Run from the repository root with Python 3 and [SQLite 3.37+](https://www.sqlite.org/stricttables.html). The report runs in memory. The migration demo uses a temporary database file. Both use only the standard library.

```sh
python3 relational/run.py
python3 relational/run.py --explain
python3 -m relational.migrate
python3 -m unittest discover -s relational -v
```

## Read the four eligible discharges

| Person | Episode | First qualifying visit | What happened |
| --- | --- | --- | --- |
| P0082 | E0082 | — | The appointment on day 14 was cancelled. The completed visit on day 31 was too late. |
| P0082 | E3082 | Day 17 | A completed appointment followed a cancellation. |
| P0099 | E0099 | — | A new admission on day 7 closed the window before the day 11 visit. |
| P0099 | E3099 | — | The same sequence occurred in April. |

An empty CSV field represents SQL `NULL`. One missing visit means no qualifying visit was recorded. The [fixture](sample.sql) deliberately selects edge cases, so its rate says little about the full cohort.

## Data model and query plan

The [schema](schema.sql) stores stays and appointments separately. Each references a person and a specialty. A stay has a source episode ID. Visits get local integer keys because a person can have multiple appointments in one specialty on the same day. The loader enables foreign keys and inserts the fixture in one transaction. [Tests](test_follow_up.py) cover invalid dates, unknown references, duplicates and rollback.

The [query](follow_up.sql) derives the relationship between events. `LEAD` finds the next admission before filtering for home discharges, so a transfer can still end a window. A correlated `MIN` finds the earliest completed same-specialty visit on days 1–30 strictly before that admission. Each discharge produces one row even if it has several matches or none. The [Spark implementation](../pyspark/episodes.sql) uses a range join and aggregation for the same result.

Two operations stand out in the [query plan](https://www.sqlite.org/eqp.html) on SQLite 3.50.4.

| Plan detail | Index design |
| --- | --- |
| `SCAN s USING INDEX stays_timeline` | Read all stays in person, admission date and episode ID order for the window function. The final output still needs a separate sort by episode ID within each person. |
| `SEARCH v USING COVERING INDEX visits_completed` | Restrict by person and specialty first, then seek within the date range. The [partial index](https://www.sqlite.org/partialindex.html) omits cancelled appointments. |

The planner can choose differently with another SQLite version or data distribution. This small example demonstrates access patterns.

## Adding a feature to a populated database

The clinic starts recording whether visits are remote or in person. How should the report handle older visits?

The [migration demo](migrate.py) loads version 1, closes the file and reopens it with eleven appointments already stored. It adds a nullable `modality` column. All historical values remain unknown. An older client writes one more appointment using its original column list. A newer client records one remote and one in-person visit.

The July snapshot still returns the same four discharges. The new report counts **seven unknown, one remote and one in-person** completed visit through 3 August. Cancelled appointments are excluded.

The upgrade checks the schema version under a write lock. Adding the column and updating the version happen in the same transaction. The [migration tests](test_migration.py) exercise retries, invalid values, an unexpected schema version and a rollback after a failed foreign-key check.
