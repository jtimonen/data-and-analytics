# Data science, analytics and data engineering

This portfolio focuses on healthcare analytics (*terveydenhuollon analytiikka* / *hälso- och sjukvårdsanalys*). The main project uses synthetic data to measure how often patients return for a follow-up visit (*seurantakäynti* / *uppföljningsbesök*) within 30 days of leaving hospital.

| Technology | Skills demonstrated |
| --- | --- |
| [PySpark & Spark SQL](pyspark/) | Window functions, date range joins, schema validation and Parquet exports |
| [SQL & SQLite](relational/) | Relational modeling, foreign keys, indexing, query plans and transactional migrations |
| [Databricks & Delta Lake](databricks/) | Batch ETL, medallion architecture, data quality checks and SQL dashboards |
| [Microsoft Azure](azure/) | Blob Storage uploads with the Python SDK, local testing with Azurite and Synapse SQL over Parquet and CSV |
| [R](forecasting/) | Time series forecasting, rolling backtests, model selection and leakage checks |
| [R & ggplot2](analysis/) | Direct standardisation, subgroup comparisons and data visualisation |
| [Python & GitHub Actions](.github/workflows/test.yml) | Automated tests for database compatibility, storage operations and reproducible extracts |

## Worked example · PySpark, SQL and R

The [synthetic patient data](pyspark/synthetic.py) (*synteettiset potilastiedot* / *syntetiska patientdata*) represent 6,000 hospital discharges (*kotiutukset* / *utskrivningar*) for 5,700 fictional patients. For each discharge, [Spark SQL](pyspark/episodes.sql) finds the first qualifying outpatient visit (*avohoitokäynti* / *öppenvårdsbesök*), if any.

The [pipeline tests](pyspark/test_pipeline.py) compare individual histories against a separate [SQLite query](relational/follow_up.sql). An [R script](analysis/follow_up.R) uses the monthly counts to compare observed and standardised rates.

![Observed follow-up fell from 74% to 64% as cardiology's share fell from 80% to 30%. With January's specialty mix, June reached 79%.](analysis/follow_up.png)

The recorded follow-up rate rose by five percentage points in each specialty (*erikoisala* / *specialitet*). The overall rate fell by ten points as the mix of discharges shifted from cardiology (*kardiologia* / *kardiologi*) to neurology (*neurologia* / *neurologi*), where the rate was lower. [Reproduce the calculation](analysis/).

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
