# Hospital stays and follow-up visits in SQLite

Two fictional patients have eight hospital stays and eleven appointments between January and July 2025. Only four stays qualify for the follow-up report. **One of the four led to a recorded visit within the follow-up window.**

The database keeps stays and appointments in separate tables. A visit counts if the patient and specialty match and the visit took place on days 1–30 after discharge, before the next inpatient admission.

## Four discharges, one qualifying visit

| Patient | Discharge | First visit counted | What happened |
| --- | --- | --- | --- |
| P0082 | 27 Jan | — | The day 14 appointment was cancelled. The visit on day 31 came one day too late. |
| P0082 | 27 Apr | Day 17 | A completed appointment followed a cancellation. |
| P0099 | 16 Jan | — | A new admission on day 7 closed the window before the day 11 visit. |
| P0099 | 16 Apr | — | The same sequence occurred in April. |

Both patients also went home in July and attended a visit later that month. The records end on 30 July, so neither July discharge has 30 days of observation. The other two stays ended in transfers. They still matter because their admission dates close earlier windows.

These two histories deliberately cover edge cases. They also serve as a check on the larger PySpark example, which must return the same four rows for these patients.

## How the query uses the data model

In `schema.sql`, each stay and appointment references a person and a specialty through foreign keys. A stay has a unique source episode ID. Appointments have local integer keys because a patient can have several appointments in the same specialty on the same day.

In `follow_up.sql`, the window function `LEAD` finds the next admission **before** the query filters out transfers. For each eligible discharge, a subquery takes the earliest qualifying visit with `MIN`. If no visit qualifies, the discharge stays in the report and the visit day is `NULL`, shown as an empty CSV field.

Two indexes support these steps. SQLite 3.50.4 produced the following plan for this sample.

| Operation | How the index helps |
| --- | --- |
| `SCAN s USING INDEX stays_timeline` | Reads stays in patient, admission date and episode ID order for the window function. The final output still needs a separate sort. |
| `SEARCH v USING COVERING INDEX visits_completed` | Finds the patient and specialty, then searches the date range. The partial index omits cancelled appointments. |

SQLite may choose a different plan for a larger database or another version.

## Adding remote visits without breaking existing reports

The migration in `migrate.py` opens a database with eleven existing appointments and adds a nullable `modality` column. Historical values remain unknown. An older client can still insert a visit using its original column list. A newer client records one remote and one in-person visit.

The July report still returns the same four discharges. A new report through 3 August counts **seven completed visits with unknown modality, one remote and one in person**.

The migration checks the schema version under a write lock and changes the table and version in one transaction. Tests cover retries, invalid values, an unexpected version and rollback after a failed foreign-key check.

## Run locally

From the repository root, use Python 3 with SQLite 3.37 or newer. The first command loads `01_relational/sample.sql` into an in-memory database. The migration uses a temporary database file. Both use the Python standard library.

```sh
python3 01_relational/run.py
python3 01_relational/run.py --explain
python3 01_relational/migrate.py
python3 -m unittest discover -s 01_relational -v
```
