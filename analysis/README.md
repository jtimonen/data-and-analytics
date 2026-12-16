# Why did recorded follow-up fall?

In this **fictional cohort**, 740 of 1,000 eligible home discharges in January had a recorded outpatient visit within 30 days. By June, only 640 did.

![Recorded 30-day follow-up falls from 74% to 64%. Holding the specialty mix at January levels gives 79% in June.](follow_up.png)

| Specialty | January discharges with a visit | June discharges with a visit | Change in rate |
| --- | ---: | ---: | ---: |
| Cardiology | 640 / 800 (80%) | 255 / 300 (85%) | +5 percentage points |
| Neurology | 100 / 200 (50%) | 385 / 700 (55%) | +5 percentage points |

Cardiology had the higher rate in both months. Its share of discharges fell from 80% to 30%, giving neurology more weight in the overall rate. This reversal is an example of [Simpson’s paradox](https://plato.stanford.edu/entries/paradox-simpson/).

## What if the specialty mix stayed the same?

**Direct standardisation** applies a common set of weights to each month’s specialty-specific rates. I used January’s discharge shares as the reference to compare June with the start of the reporting period.

| June measure | Cardiology + neurology | Rate |
| --- | --- | ---: |
| Observed | 0.30 × 85% + 0.70 × 55% | **64%** |
| Standardised to January | 0.80 × 85% + 0.20 × 55% | **79%** |

The observed rate describes the actual mix of discharges. The standardised rate compares months at a fixed specialty mix. Neither measure establishes whether follow-up was indicated or delivered elsewhere. The [extraction rules](../pyspark/episodes.sql) count each eligible discharge once when a completed same-specialty visit occurs on days 1–30 before the next admission.

## Reproduce the chart

Run `Rscript analysis/follow_up.R` from the repository root with **ggplot2** and **ragg** installed. The [script](follow_up.R) uses the [12 aggregate rows](../pyspark/report/follow_up.csv), checks the reported trends and writes the PNG. Spark is only needed to regenerate the input.
