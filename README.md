# Data science, analytics and data engineering

This portfolio focuses on healthcare analytics. The main project follows 5,700 fictional patients across 6,000 hospital discharges, from individual stay and appointment records to a monthly report. Two independent projects use Strava activities and historical temperatures.

| Technology | Skills demonstrated |
| --- | --- |
| [SQL & SQLite](relational/README.md) | Model hospital stays and appointments, tune queries with indexes and migrate the schema without breaking existing reports. |
| [PySpark & Spark SQL](pyspark/README.md) | Link visits to discharges with window functions and range joins, validate the results and write Parquet files. |
| [Microsoft Azure](azure/README.md) | Test Python uploads to Blob Storage with Azurite and write Synapse SQL queries for Parquet and CSV. |
| [R & ggplot2](analysis/README.md) | Compare follow-up rates across specialties and visualise the effect of a changing patient mix using direct standardisation. |
| [Databricks & Delta Lake](databricks/README.md) | Build a batch ETL pipeline using the medallion architecture, deduplicate Strava activities and create a SQL dashboard. |
| [R](forecasting/README.md) | Forecast monthly temperatures, compare models with rolling backtests and test for data leakage. |

## Follow-up after a hospital stay

In the synthetic data, the **30-day follow-up rate fell from 74% in January to 64% in June**. Yet it rose by five percentage points in both cardiology and neurology.

![Follow-up rates from January to June. Holding the specialty mix constant gives a June rate of 79%, compared with the observed 64%.](analysis/follow_up.png)

Cardiology had the higher rate throughout, but its share of discharges fell from 80% to 30%. Applying January’s mix of specialties to June’s rates gives **79%**. That is five points above January, matching the improvement in each specialty.

### What counts as follow-up?

- An **outpatient visit** (*avohoitokäynti* / *öppenvårdsbesök*) counts if it took place in the same specialty on days 1–30 after discharge and before any readmission.
- The **follow-up rate** (*osuus kotiutuksista, joita seurasi avohoitokäynti* / *andel utskrivningar som följdes av ett öppenvårdsbesök*) is the percentage of eligible discharges home with at least one such visit. Two visits after the same stay count once.
