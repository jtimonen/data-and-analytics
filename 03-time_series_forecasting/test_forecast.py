"""Check temporal splits, seasonal alignment and selection with real MLlib fits."""

from unittest import TestCase

from forecast import calendar, forecast, local_session


class ForecastTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark = local_session()
        cls.addClassCleanup(cls.spark.stop)

    def test_linear_trend_and_seasonality(self):
        months = calendar("2019-08", 61)
        values = [10.0 + 2 * i + (i % 12) ** 2 for i in range(len(months))]
        fit = forecast(self.spark, list(zip(months, values)))
        self.assertEqual(fit.months[0], "2024-09")
        self.assertEqual(fit.months[-1], "2025-08")
        self.assertEqual(fit.selected, "seasonal_trend")
        self.assertAlmostEqual(fit.validation["seasonal_naive"], 24)
        self.assertAlmostEqual(fit.holdout[fit.selected], 0)
        for i, prediction in enumerate(fit.predictions, start=len(values)):
            self.assertAlmostEqual(prediction, 10.0 + 2 * i + (i % 12) ** 2)

    def test_holdout_has_no_influence_on_selection(self):
        months = calendar("2020-03", 48)
        periodic = [float(i % 12) for i in range(48)]
        original = forecast(self.spark, list(zip(months, periodic)))
        revised = periodic[:36] + [v + 20 for v in periodic[36:]]
        changed = forecast(self.spark, list(zip(months, revised)))
        self.assertEqual(original.validation, changed.validation)
        self.assertEqual(changed.selected, "seasonal_naive")
        self.assertEqual(changed.holdout[changed.selected], 20)
        # Production predictions can use the now-observed final year.
        self.assertEqual(changed.predictions, revised[-12:])

    def test_reject_short_histories_gaps_and_nonfinite_observations(self):
        history = [(m, 1.0) for m in calendar("2021-01", 49)]
        for bad in (history[:47], history[:12] + history[13:],
                    history[:-1] + [(history[-1][0], float("nan"))]):
            with self.assertRaises(ValueError):
                forecast(self.spark, bad)
