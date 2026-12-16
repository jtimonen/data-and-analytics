import gzip
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from migrate import upgrade
from run import ADMISSIONS, EDSTAYS, QUERY, episodes, load


class ReturnsTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        (self.folder / "admissions.csv").write_text(
            ADMISSIONS + ",unused\n"
            "a,index,2024-01-01 09:00:00,2024-01-02 12:00:00,HOME,0,x\n"
            "a,next,2024-01-03 12:00:00,2024-01-04 12:00:00,REHAB,0,x\n"
            "b,second,2024-01-01 08:00:00,2024-01-02 12:00:00,HOME HEALTH CARE,0,x\n"
            "c,third,2024-01-02 11:00:00,2024-01-02 12:00:00,HOME,0,x\n"
            "d,last,2024-01-01 11:00:00,2024-01-02 12:00:00,HOME,1,x\n"
        )

    def arrivals(self, *rows):
        with gzip.open(self.folder / "edstays.csv.gz", "wt") as file:
            print(EDSTAYS + ",arrival_transport", *rows, sep="\n", file=file)

    def test_return_windows_and_ties(self):
        self.arrivals(
            "a,,early,2024-01-02 12:00:00,WALK IN",
            "a,index,same,2024-01-02 12:00:01,WALK IN",
            "a,next,arrival,2024-01-03 12:00:00,AMBULANCE",
            "b,,2,2024-02-01 12:00:00,WALK IN",
            "b,,10,2024-02-01 12:00:00,WALK IN",
            "c,,late,2024-02-01 12:00:01,WALK IN",
        )
        a, b, c = episodes(self.folder)
        self.assertEqual((a["ed_stay_id"], a["hours_to_ed"], a["hours_to_readmission"]),
                         ("arrival", 24.0, 24.0))
        self.assertEqual((b["ed_stay_id"], b["hours_to_ed"]), ("10", 720.0))
        self.assertIsNone(c["ed_stay_id"])
        self.assertIsNone(c["hours_to_ed"])
        self.assertIsNone(c["hours_to_readmission"])

    def test_arrival_after_readmission_is_excluded(self):
        self.arrivals("a,,after,2024-01-03 12:00:01,WALK IN")
        a = next(episodes(self.folder))
        self.assertIsNone(a["hours_to_ed"])
        self.assertEqual(a["hours_to_readmission"], 24.0)

    def test_exact_thirty_day_readmission_without_ed_visit(self):
        self.arrivals()
        with (self.folder / "admissions.csv").open("a") as file:
            file.write("b,on_time,2024-02-01 12:00:00,2024-02-02 12:00:00,DIED,1,x\n")
            file.write("c,late,2024-02-01 12:00:01,2024-02-02 12:00:00,DIED,1,x\n")
        _, b, c = episodes(self.folder)
        self.assertEqual(b["hours_to_readmission"], 720.0)
        self.assertIsNone(b["ed_stay_id"])
        self.assertIsNone(c["hours_to_readmission"])

    def test_cross_patient_link_rolls_back_both_imports(self):
        self.arrivals("b,index,wrong,2024-01-03 12:00:00,WALK IN")
        with self.assertRaises(sqlite3.IntegrityError):
            load(self.db, self.folder)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM admissions").fetchone()[0], 0)

    def test_upgrade_preserves_the_report_and_original_insert(self):
        self.arrivals("b,,walk,2024-01-03 12:00:01,WALK IN")
        load(self.db, self.folder)
        original = self.db.execute(QUERY).fetchall()
        self.assertTrue(upgrade(self.db, self.folder))
        self.assertFalse(upgrade(self.db, self.folder))
        self.assertEqual(self.db.execute(QUERY).fetchall(), original)
        self.assertEqual(self.db.execute("SELECT arrival_transport FROM edstays").fetchone()[0], "WALK IN")
        self.db.execute(f"INSERT INTO edstays ({EDSTAYS}) VALUES ('c',NULL,'extra','2024-03-01 12:00:00')")
        missing = self.db.execute("SELECT COUNT(*) FROM edstays WHERE arrival_transport IS NULL")
        self.assertEqual(missing.fetchone()[0], 1)

    def test_wrong_extract_rolls_back_the_migration(self):
        self.arrivals("b,,walk,2024-01-03 12:00:01,WALK IN")
        load(self.db, self.folder)
        self.arrivals("b,,walk,2024-01-03 12:00:02,WALK IN")
        with self.assertRaises(ValueError):
            upgrade(self.db, self.folder)
        self.assertEqual(self.db.execute("PRAGMA user_version").fetchone()[0], 1)
        self.assertEqual([r[1] for r in self.db.execute("PRAGMA table_info(edstays)")], EDSTAYS.split(","))
