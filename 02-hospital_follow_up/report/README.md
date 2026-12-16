# Monthly follow-up rates in R

## 1. Technologies and skills

**R and ggplot2** compare an observed rate with a directly standardised rate. Fixing the specialty mix helps distinguish changes in follow-up within specialties from changes in the groups being compared.

## 2. Data flow

The PySpark job writes `follow_up.csv` with monthly counts by specialty. The **follow-up rate** (*osuus kotiutuksista, joita seurasi avohoitokäynti* / *andel utskrivningar som följdes av ett öppenvårdsbesök*) is the share of eligible discharges followed by a completed **outpatient visit** (*avohoitokäynti* / *öppenvårdsbesök*) in the same specialty within 30 days, before readmission.

`follow_up.R` uses each month's actual counts for the observed rate and the first month's specialty proportions for the adjusted rate. If a reference specialty is missing later, the adjusted rate is unavailable for that month.

![Observed and standardised monthly rates for the included synthetic data](follow_up.png)

## 3. Setup and run

Use R with **ggplot2** and **ragg**. Run from the repository root with the included CSV or regenerate it first with `python 02-hospital_follow_up/run.py` in the PySpark environment.

```sh
Rscript -e 'install.packages(c("ggplot2", "ragg"), repos="https://cloud.r-project.org")'
Rscript 02-hospital_follow_up/follow_up.R 02-hospital_follow_up/report/follow_up.csv ../rates.png > ../rates.csv
```

For another reporting period, substitute the monthly CSV from that run. The PNG and CSV contain the same two series.
