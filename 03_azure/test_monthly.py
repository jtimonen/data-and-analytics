import sqlite3
import unittest

from monthly import BIRTHS, MONTH, YEAR, load, parse_births


class MonthlyTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)

    def test_append_correct_and_repeat(self):
        months = [(f"2012-{n:02}", n) for n in range(1, 13)]
        self.assertEqual(load(self.db, "sales", "CSV", months)[1], 12)
        self.assertEqual(load(self.db, "sales", "CSV", months)[1], 0)
        rows, changed = load(self.db, "sales", "CSV", [("2013-01", 8), ("2012-01", 3)])
        self.assertEqual((len(rows), changed), (13, 2))
        load(self.db, "costs", "CSV", [("2013-01", 80)])
        query = "SELECT annual_change FROM annual_changes WHERE series='sales' AND month='2013-01'"
        self.assertEqual(self.db.execute(query).fetchone(), (5,))

    def test_bad_batch_does_not_change_existing_values(self):
        load(self.db, "sales", "CSV", [("2019-01", 1)])
        for batch in [[("2019-01", 5), ("2019-03", 3)], [("2019-02", float("inf"))],
                      [("2019-02", 1), ("2019-02", 2)], [("2019-15", 10)]]:
            with self.assertRaises(ValueError):
                load(self.db, "sales", "CSV", batch)
        self.assertEqual(self.db.execute("SELECT value FROM observations").fetchall(), [(1,)])

    def test_reconcile_official_totals(self):
        data = [{"key": ["2010", f"M{n:02}"], "values": ["2"]} for n in range(1, 13)]
        data.append({"key": ["2010", "SSS"], "values": ["24"]})
        response = {"columns": [{"code": c} for c in (YEAR, MONTH, BIRTHS)], "data": data}
        self.assertEqual(len(parse_births(response)), 12)
        data[0]["values"] = ["0"]
        with self.assertRaisesRegex(ValueError, "total"):
            parse_births(response)
