import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from migrate import migrate_file, upgrade
from run import CUTOFF, QUERY, database


class MigrationTest(unittest.TestCase):
    def test_existing_database_and_both_insert_formats(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "clinic.sqlite"
            with database(path) as db:
                report = db.execute(QUERY, CUTOFF).fetchall()
                visits = db.execute("SELECT * FROM visits ORDER BY visit_id").fetchall()

            self.assertTrue(migrate_file(path))
            self.assertFalse(migrate_file(path))
            with closing(sqlite3.connect(path)) as db:
                db.row_factory = sqlite3.Row
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
                rows = db.execute("SELECT * FROM visits ORDER BY visit_id").fetchall()
                self.assertEqual(list(map(tuple, rows)), [tuple(row) + (None,) for row in visits])
                self.assertEqual(db.execute(QUERY, CUTOFF).fetchall(), report)

                # The original writer names only the fields it knows.
                db.execute("""
                    INSERT INTO visits (person_id, specialty, visited_on, status)
                    VALUES ('P0082', 'cardiology', '2025-08-01', 'completed')
                """)
                db.executemany("""
                    INSERT INTO visits (person_id, specialty, visited_on, status, modality)
                    VALUES ('P0099', 'cardiology', '2025-08-02', ?, ?)
                """, [('completed', 'remote'), ('completed', 'in_person'), ('cancelled', 'remote')])
                counts = db.execute("""
                    SELECT channel, completed FROM completed_by_modality WHERE month = '2025-08'
                """)
                self.assertEqual(dict(counts), {"unknown": 1, "remote": 1, "in_person": 1})
                self.assertEqual(db.execute(QUERY, CUTOFF).fetchall(), report)
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("UPDATE visits SET modality = 'typo'")

    def test_failed_validation_rolls_back_column_view_and_version(self):
        with database() as db:
            db.execute("PRAGMA foreign_keys = OFF")
            with db:
                db.execute("UPDATE visits SET person_id = 'missing' WHERE visit_id = 1")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "Foreign key"):
                upgrade(db)
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertNotIn("modality", [r["name"] for r in db.execute("PRAGMA table_info(visits)")])
            self.assertIsNone(db.execute(
                "SELECT name FROM sqlite_schema WHERE name='completed_by_modality'"
            ).fetchone())

    def test_rejects_an_unrecognised_database(self):
        with database() as db:
            db.execute("PRAGMA user_version = 3")
            with self.assertRaisesRegex(ValueError, "version"):
                upgrade(db)
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("PRAGMA user_version = 1")
            with self.assertRaisesRegex(ValueError, "schema"):
                upgrade(db)

    def test_a_typo_does_not_create_a_database(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "missing.sqlite"
            with self.assertRaises(sqlite3.OperationalError):
                migrate_file(path)
            self.assertFalse(path.exists())
