# Time series forecasting and backtesting in R

At Nottingham Castle, a model using seasonal patterns and a linear trend predicted the monthly temperatures of 1939 with an average absolute error of **0.848 °C**. Repeating the previous year's temperatures gave an error of **0.944 °C**.

## Selecting a model before seeing 1939

R’s built-in `nottem` series contains 240 monthly average temperatures from 1920 to 1939. The script converts them to Celsius. Each December from 1929 through 1937, it fits three models using observations up to that point and predicts the next twelve months.

The model with the lowest mean absolute error (MAE) across 108 predictions advances to the 1939 comparison against the baseline. This leaves the final year out of model selection.

| Forecast | Validation MAE | 1939 holdout MAE |
| --- | ---: | ---: |
| Same month last year | 1.466 °C | 0.944 °C |
| Historical mean for each month | 1.046 °C | — |
| Month effects plus a shared linear trend | **1.022 °C** | **0.848 °C** |

Most of the validation gain came from averaging past years. Adding a trend reduced MAE by just **0.024 °C**. A single station and twelve holdout months give limited evidence about performance elsewhere.

## Run locally

From the repository root, use a standard R installation. The data and all required packages come with R.

```sh
Rscript --vanilla 06_forecasting/forecast.R
```

The script prints the errors for each year and checks for data leakage by hiding all temperatures after each cutoff and verifying that the predictions stay the same.
