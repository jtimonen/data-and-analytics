import sqlite3
import unittest

from relational.migrate import BY_MODALITY, simulate_writers, upgrade
from relational.run import CUTOFF, QUERY, database


class MigrationTest(unittest.TestCase):
    def test_existing_rows_and_old_clients_survive_upgrade(self):
        with database() as db:
            report = db.execute(QUERY, CUTOFF).fetchall()
            old = db.execute("SELECT * FROM visits ORDER BY visit_id").fetchall()
            upgrade(db)
            upgrade(db)
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
            new = db.execute("SELECT * FROM visits ORDER BY visit_id").fetchall()
            self.assertEqual([tuple(row) + (None,) for row in old], list(map(tuple, new)))

            simulate_writers(db)
            self.assertEqual(db.execute(QUERY, CUTOFF).fetchall(), report)
            self.assertEqual(
                dict(db.execute(BY_MODALITY)), {"unknown": 7, "remote": 1, "in_person": 1}
            )
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE visits SET modality = 'typo'")

    def test_failed_validation_rolls_back_schema_and_version(self):
        with database() as db:
            # Simulate a legacy import that left an orphan before the migration.
            db.execute("PRAGMA foreign_keys = OFF")
            with db:
                db.execute("UPDATE visits SET person_id = 'missing' WHERE visit_id = 1")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "Foreign key"):
                upgrade(db)
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            columns = [r["name"] for r in db.execute("PRAGMA table_info(visits)")]
            self.assertNotIn("modality", columns)

    def test_rejects_an_unrecognised_database(self):
        with database() as db:
            db.execute("PRAGMA user_version = 3")
            with self.assertRaises(ValueError):
                upgrade(db)
