# Juho Timonen, PhD

**Data science · Analytics · Data engineering**

I build statistical models and the software that turns raw data into reproducible analyses. At [Generable](https://www.generable.com/), I work with clinical trial data and lead modeling for [VeloMetrix](https://velometrix.ai/), an application for studying how drugs move through the body and how they affect it.

[Publications](https://jtimonen.github.io/publications.html) · [Research software](https://jtimonen.github.io/software.html) · [GitHub](https://github.com/jtimonen) · [LinkedIn](https://www.linkedin.com/in/jtimo/)

## Selected projects

| Project | Question | Implementation |
| --- | --- | --- |
| [Temperature forecasting](forecasting/) | How much does a trend add to a seasonal forecast? | [Rolling backtests in R](forecasting/forecast.R) with a held-out year and a check for data leakage |
| [Strava lakehouse](databricks/) | How does my training change with the seasons? | [Databricks notebooks](databricks/pipeline/) that build Delta tables and a [dashboard](databricks/img/db.png) |
| [Longitudinal data extraction](pyspark/) | Which outpatient visit belongs to each hospital stay? | [Spark SQL](pyspark/episodes.sql) and [PySpark](pyspark/run.py) linking records for 5,700 fictional patients |
| [Relational data modeling](relational/) | Can a new feature ship without breaking existing reports? | [SQLite schema](relational/schema.sql), [transactional migration](relational/migrate.py) and [compatibility tests](relational/test_migration.py) |
| [Azure storage and analytics](azure/) | How do individual histories and monthly reports differ? | [Synapse SQL over Parquet](azure/patient_episodes.sql) and a [Python Blob Storage client](azure/publish.py) tested with Azurite |
| [Explaining a change in rates](analysis/) | Can the overall trend reverse within every group? | [Direct standardisation and visualisation in R](analysis/follow_up.R) |

## One result in detail

In the synthetic hospital data, **6,000 discharges belong to 5,700 people**. One person has a visit on day 31 after one stay and day 17 after another. Only the second falls inside the 30-day window. [Trace both stays in SQL](relational/sample.sql) or [compare the SQLite and Spark results](pyspark/test_pipeline.py).

![The observed follow-up rate fell from 74% to 64% as cardiology's share fell from 80% to 30%. With January's specialty mix, June reached 79%.](analysis/follow_up.png)

Recorded follow-up rose by five percentage points in each specialty, yet fell by ten points overall. The share of discharges from cardiology, the specialty with the higher rate, fell from 80% to 30%. [Holding the mix fixed](analysis/) reveals the within-specialty change.

## Research and open-source software

- **Anticoagulation in atrial fibrillation.** I co-authored an [ENGAGE AF–TIMI 48 analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC12948610/) of 5,380 participants treated with edoxaban. The study combined drug concentration measurements and clinical events to model stroke and bleeding risks.
- **Longitudinal biomarkers.** My [doctoral research at Aalto University](https://research.aalto.fi/en/publications/bayesian-ordinary-differential-equation-and-gaussian-process-mode/) included biomarkers associated with the development of type 1 diabetes. I wrote [lgpr](https://github.com/jtimonen/lgpr) and [lgpr2](https://github.com/jtimonen/lgpr2) for interpretable Gaussian process models in R and Stan. See the [tutorials](https://jtimonen.github.io/lgpr-usage/) and [scalability experiments](https://github.com/jtimonen/scalable-mixed-domain-GPs).
- **Reliable numerical inference.** I built [odemodeling](https://github.com/jtimonen/odemodeling) to fit Bayesian differential equation models and check how solver settings affect the conclusions. The [paper](https://doi.org/10.1002/sta4.614) and [reproduction code](https://github.com/jtimonen/numapprox-is) describe the method.

## Run locally

From the repository root, try any of these examples. The first two use the Python standard library with SQLite 3.37 or newer. The forecast uses base R.

```sh
python3 relational/run.py
python3 -m relational.migrate
Rscript --vanilla forecasting/forecast.R
```

For the full Python suite, use Python 3.12 and a JDK 17 or 21 with `JAVA_HOME` set. No cloud account is required.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r pyspark/requirements.txt -r azure/requirements.txt
make test
make extract
```

The [Azure instructions](azure/) cover the local Blob emulator and optional Synapse queries. The [Databricks job](databricks/) requires a workspace and includes a small sample export.
