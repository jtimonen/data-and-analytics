import unittest

from run import local_session, monthly_rates


class RateTest(unittest.TestCase):
    def test_reference_weights_and_missing_specialty(self):
        spark = local_session()
        self.addCleanup(spark.stop)
        counts = spark.createDataFrame([
            ("2021-08", "a", 30, 15), ("2021-08", "b", 10, 10),
            ("2021-09", "a", 10, 6), ("2021-09", "b", 30, 27),
            ("2021-10", "a", 10, 8),
        ], ["discharge_month", "specialty", "eligible", "followed_up"])
        actual = monthly_rates(counts).select("observed_pct", "standardised_pct").collect()
        self.assertEqual(actual, [(62.5, 62.5), (82.5, 67.5), (80.0, None)])
