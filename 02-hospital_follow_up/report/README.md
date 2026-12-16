# Monthly follow-up rates

## 1. Technologies and skills

**Spark SQL** calculates the percentage of hospital stays followed by a visit. **Matplotlib** plots the same monthly results that PySpark exports to CSV. The chart can be regenerated without access to individual records.

## 2. Data flow

The PySpark job writes `follow_up.csv` with monthly counts by specialty. The **follow-up rate** (*osuus kotiutuksista, joita seurasi avohoitokäynti* / *andel utskrivningar som följdes av ett öppenvårdsbesök*) is the share of eligible discharges followed by a completed **outpatient visit** (*avohoitokäynti* / *öppenvårdsbesök*) in the same specialty within 30 days, before readmission.

`trend.sql` calculates the observed percentage from each month's counts. For the standardised percentage it weights each specialty by its share of discharges in the first month. If a reference specialty is missing later, the adjusted rate is unavailable for that month. `chart.py` renders the two series in `follow_up.png`.

![Observed and standardised monthly rates for the included synthetic data](follow_up.png)

## 3. Setup and run

**User flow**

Use Python 3.12 and JDK 17 or 21 with `JAVA_HOME` set. From the repository root, run the following to plot the included synthetic counts in a new directory.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r 02-hospital_follow_up/requirements.txt
python 02-hospital_follow_up/run.py --counts 02-hospital_follow_up/report/follow_up.csv --output-dir ../rates
```

Open `../rates/rates.png` and `../rates/rates.csv`. For another reporting period, use the `follow_up.csv` from that run and choose a new output directory. Running `python 02-hospital_follow_up/run.py` without arguments rebuilds this folder's CSV and chart from synthetic records.
