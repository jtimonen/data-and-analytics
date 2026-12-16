# Monthly follow-up rates

![Observed and standardised follow-up rates by discharge month](follow_up.png)

The PySpark example generates this chart and `follow_up.csv` from synthetic records. Each CSV row gives the number of eligible discharges and how many had a qualifying visit, grouped by month and specialty.

The observed rate fell from 74% to 64% as a larger share of discharges came from neurology, where follow-up was less frequent. With January's specialty mix held fixed, the rate rose from 74% to 79%.

## Recreate the chart from counts

After the [local setup](../README.md#3-setup-and-run), run this command from the repository root. It needs only the counts CSV.

```sh
python 02-hospital_follow_up/run.py --counts 02-hospital_follow_up/report/follow_up.csv --output-dir ../rates
```

Open `../rates/rates.png` for the chart and `../rates/rates.csv` for the percentages. To plot your own counts, supply a CSV with the same columns and choose a new output directory. If a specialty from the first month is missing later, the standardised line has a gap for that month.
