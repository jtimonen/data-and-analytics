# Monthly follow-up rates

## 1. Technologies and skills

**Spark SQL** calculates monthly follow-up rates from counts by specialty. **Matplotlib** plots the observed and standardised rates. You can recreate the chart from `follow_up.csv` without access to individual records.

## 2. Data flow

The PySpark job writes `follow_up.csv` with monthly counts by specialty. The **follow-up rate** (*osuus kotiutuksista, joita seurasi avohoitokäynti* / *andel utskrivningar som följdes av ett öppenvårdsbesök*) is the share of eligible discharges followed by a completed **outpatient visit** (*avohoitokäynti* / *öppenvårdsbesök*) in the same specialty within 30 days, before readmission.

`trend.sql` calculates the observed percentage from each month's counts. For the standardised percentage it weights each specialty by its share of discharges in the first month. If a reference specialty is missing later, the chart leaves a gap in the standardised line for that month.

![Observed and standardised monthly rates for the included synthetic data](follow_up.png)

## 3. Setup and run

Use Python 3.12 and JDK 17 or 21 with `JAVA_HOME` set. From the repository root, run the following to plot the included synthetic counts in a new directory.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 02-hospital_follow_up/requirements.txt
python 02-hospital_follow_up/run.py --counts 02-hospital_follow_up/report/follow_up.csv --output-dir ../rates
```

Open `../rates/rates.png` to compare the trends and `../rates/rates.csv` for the monthly percentages. To plot a different period, point `--counts` at that period's `follow_up.csv` and choose a new output directory.

Running `python 02-hospital_follow_up/run.py` without arguments regenerates this folder's `follow_up.csv` and `follow_up.png` from synthetic records.
