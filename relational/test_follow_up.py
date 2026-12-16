import sqlite3
import unittest

from relational.run import CUTOFF, QUERY, database, episodes


def first_days(db, cutoff=CUTOFF):
    return {row["episode_id"]: row["first_visit_day"] for row in db.execute(QUERY, cutoff)}


class FollowUpTest(unittest.TestCase):
    def test_histories_keep_misses_and_exclude_transfers_and_incomplete_windows(self):
        self.assertEqual(
            [(r["episode_id"], r["next_admission_day"], r["first_visit_day"]) for r in episodes()],
            [("E0082", None, None), ("E3082", None, 17), ("E0099", 7, None), ("E3099", 7, None)],
        )

    def test_window_boundaries_specialty_and_repeated_visits(self):
        with database() as db:
            insert = """
                INSERT INTO visits (person_id, specialty, visited_on, status)
                VALUES (?, ?, ?, ?)
            """
            db.executemany(
                insert,
                [
                    ("P0082", "cardiology", "2025-01-27", "completed"),  # day 0
                    ("P0082", "neurology", "2025-01-28", "completed"),
                    ("P0099", "cardiology", "2025-01-23", "completed"),  # readmission
                ],
            )
            days = first_days(db)
            self.assertIsNone(days["E0082"])
            self.assertIsNone(days["E0099"])

            db.execute(insert, ("P0082", "cardiology", "2025-02-26", "completed"))
            self.assertNotIn("E0082", first_days(db, {"observed_through": "2025-02-25"}))
            self.assertEqual(first_days(db, {"observed_through": "2025-02-26"})["E0082"], 30)
            db.execute(insert, ("P0082", "cardiology", "2025-01-28", "completed"))
            self.assertEqual(first_days(db)["E0082"], 1)
            self.assertEqual(len(db.execute(QUERY, CUTOFF).fetchall()), 4)

    def test_invalid_records_are_rejected(self):
        with database() as db:
            for statement in (
                "INSERT INTO stays SELECT * FROM stays WHERE episode_id = 'E0082'",
                "INSERT INTO specialties VALUES ('duplicate', 'Kardiologia')",
                "UPDATE visits SET person_id = 'missing'",
                "UPDATE stays SET specialty = 'missing'",
                "UPDATE visits SET status = 'unknown'",
                "UPDATE visits SET visited_on = '2025-02-29'",
                "UPDATE stays SET discharged_on = '2024-12-01'",
            ):
                with self.subTest(statement=statement), self.assertRaises(sqlite3.IntegrityError):
                    db.execute(statement)

    def test_failed_load_rolls_back_the_whole_transaction(self):
        with database() as db:
            with self.assertRaises(sqlite3.IntegrityError), db:
                db.execute("INSERT INTO persons VALUES ('P0100')")
                db.execute(
                    "INSERT INTO visits VALUES (NULL, 'P0100', 'unknown', '2025-06-01', 'completed')"
                )
            row = db.execute("SELECT 1 FROM persons WHERE person_id = 'P0100'").fetchone()
            self.assertIsNone(row)
