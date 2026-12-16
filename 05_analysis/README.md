# Direct standardisation and visualisation in R

In this fictional hospital dataset, 740 of 1,000 January discharges home were followed by an outpatient visit within 30 days. In June, that figure fell to 640 of 1,000. **Both specialties saw their own follow-up rates rise.**

![Recorded 30-day follow-up falls from 74% to 64%. Holding the specialty mix at January levels gives 79% in June.](follow_up.png)

| Specialty | January discharges with a visit | June discharges with a visit | Change in rate |
| --- | ---: | ---: | ---: |
| Cardiology | 640 / 800 (80%) | 255 / 300 (85%) | +5 percentage points |
| Neurology | 100 / 200 (50%) | 385 / 700 (55%) | +5 percentage points |

Cardiology had the higher rate in both months. Its share of discharges fell from 80% to 30%, giving neurology more weight in the overall rate. This reversal is an example of Simpson’s paradox.

## Standardising to a fixed specialty mix

**Direct standardisation** applies the same weights to each month’s specialty-specific rates. Here, January’s discharge shares set the weights for every month.

| June measure | Cardiology + neurology | Rate |
| --- | --- | ---: |
| Observed | 0.30 × 85% + 0.70 × 55% | **64%** |
| Standardised to January | 0.80 × 85% + 0.20 × 55% | **79%** |

The observed rate describes what happened in June. The standardised rate estimates what June’s rate would have been if the two specialties had accounted for the same shares of discharges as in January.

## What counts as follow-up?

- An **outpatient visit** (*avohoitokäynti* / *öppenvårdsbesök*) counts if it took place in the same specialty on days 1–30 after discharge and before any readmission.
- The **follow-up rate** (*osuus kotiutuksista, joita seurasi avohoitokäynti* / *andel utskrivningar som följdes av ett öppenvårdsbesök*) is the percentage of eligible discharges home with at least one such visit. Two visits after the same stay count once.

These records cannot tell us whether follow-up was needed or took place elsewhere.

## Reproduce the chart

The repository includes the twelve monthly counts by specialty in `02_pyspark/report/follow_up.csv`. With **ggplot2** and **ragg** installed, run the following command from the repository root.

```sh
Rscript 05_analysis/follow_up.R
```

The script prints both rates for all six months, checks the trends and writes `05_analysis/follow_up.png`. Spark is only needed to regenerate the input.
