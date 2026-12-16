"""Evaluate one-year forecasts at successive points in a monthly history."""

from dataclasses import dataclass
from datetime import date
import math
from statistics import mean

from pyspark.ml.feature import VectorAssembler
from pyspark.ml.regression import LinearRegression
from pyspark.sql import SparkSession, functions as F

YEAR = 12
MIN_HISTORY = 4 * YEAR
WINDOW = 5 * YEAR
MODELS = {
    "seasonal_naive": "Same month last year",
    "monthly_means": "Recent monthly averages",
    "seasonal_trend": "Seasonal regression with trend",
}


@dataclass(frozen=True)
class Forecast:
    months: list[str]
    predictions: list[float]
    selected: str
    validation: dict[str, float]
    holdout: dict[str, float]


def local_session():
    return (SparkSession.builder.appName("time-series-forecast")
            .master("local[2]").config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "4").getOrCreate())


def calendar(first, size):
    start = date.fromisoformat(first + "-01")
    offset = YEAR * start.year + start.month - 1
    return [f"{i // YEAR:04d}-{i % YEAR + 1:02d}" for i in range(offset, offset + size)]


def features(spark, months, values):
    """Only time and calendar month are knowable for the entire next year."""
    rows = [(i, int(month[-2:]), value)
            for i, (month, value) in enumerate(zip(months, values + [None] * YEAR, strict=True))]
    data = spark.createDataFrame(rows, "period int, month int, value double")
    # January is the reference month. The intercept accounts for its level.
    indicators = {f"m{m}": (F.col("month") == m).cast("double") for m in range(2, 13)}
    assembler = VectorAssembler(inputCols=["period", *indicators], outputCol="features")
    return assembler.transform(data.withColumns(indicators)).select("period", "features", "value")


def predict_year(frame, past):
    """Fit on the prefix only. Local trends can change over a long history."""
    cutoff = len(past)
    training = frame.where(F.col("period").between(max(0, cutoff - WINDOW), cutoff - 1))
    future = frame.where(F.col("period").between(cutoff, cutoff + YEAR - 1)).drop("value")
    model = LinearRegression(labelCol="value", solver="normal").fit(training)
    rows = model.transform(future).orderBy("period").select("prediction").collect()
    recent = past[-WINDOW:]
    return {
        "seasonal_naive": past[-YEAR:],
        "monthly_means": [mean(recent[i::-YEAR]) for i in range(-YEAR, 0)],
        "seasonal_trend": [row.prediction for row in rows],
    }


def forecast(spark, history):
    n = len(history)
    if n < MIN_HISTORY:
        raise ValueError(f"Need at least {MIN_HISTORY} monthly observations")
    months = calendar(history[0][0], n + YEAR)
    values = [float(value) for _, value in history]
    if months[:n] != [month for month, _ in history] or not all(map(math.isfinite, values)):
        raise ValueError("Expected consecutive months with finite values")

    frame = features(spark, months, values).cache()

    def score(cutoff):
        predictions = predict_year(frame, values[:cutoff])
        actual = values[cutoff:cutoff + YEAR]
        return {name: mean(abs(p - y) for p, y in zip(series, actual, strict=True))
                for name, series in predictions.items()}

    try:
        # Keep at least two training years. Never use the final year to pick a model.
        cutoffs = range(n - 2 * YEAR, 2 * YEAR - 1, -YEAR)
        folds = [score(i) for i in cutoffs[:9]]
        validation = {name: mean(fold[name] for fold in folds) for name in MODELS}
        selected = min(validation, key=validation.get)
        holdout = score(n - YEAR)
        predictions = predict_year(frame, values)[selected]
        if not all(map(math.isfinite, [*validation.values(), *holdout.values(), *predictions])):
            raise ValueError("Forecast or evaluation produced non-finite numbers")
        return Forecast(months[-YEAR:], predictions, selected, validation, holdout)
    finally:
        frame.unpersist()
