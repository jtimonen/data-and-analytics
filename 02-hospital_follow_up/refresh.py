# Databricks notebook source
# MAGIC %md
# MAGIC # Refresh monthly counts and compare follow-up rates
# MAGIC Choose a Unity Catalog input volume and a dedicated output schema.
# MAGIC The notebook saves counts by month and specialty in `follow_up_monthly` and displays the observed and standardised monthly rates.

# COMMAND ----------

from datetime import date
import re

from run import extract, monthly_rates, read_sources, summarize

dbutils.widgets.text("input_dir", "")
dbutils.widgets.text("observed_through", "")
dbutils.widgets.text("report_schema", "")

# COMMAND ----------

input_dir = dbutils.widgets.get("input_dir").strip()
schema = dbutils.widgets.get("report_schema").strip()
if not input_dir.startswith("/Volumes/"):
    raise ValueError("Set input_dir to a Unity Catalog volume directory.")
if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*\.[a-zA-Z_][a-zA-Z0-9_]*", schema):
    raise ValueError("Set report_schema to catalog.schema using letters, numbers and underscores.")
cutoff = date.fromisoformat(dbutils.widgets.get("observed_through"))
stays, visits = read_sources(spark, input_dir)
counts = summarize(extract(stays, visits, cutoff))
if not counts.take(1):
    raise ValueError("No eligible discharges. No changes were made to follow_up_monthly.")

# COMMAND ----------

table = f"{schema}.follow_up_monthly"
counts.write.format("delta").mode("overwrite").saveAsTable(table)
display(monthly_rates(spark.table(table)))
