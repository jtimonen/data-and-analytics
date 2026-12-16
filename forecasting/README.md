# Time series forecasting and backtesting in R

The [backtest](forecast.R) compares three models on [R’s Nottingham Castle series](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/nottem.html), 240 monthly average temperatures from 1920–1939, converted to Celsius.

Each December from 1929 through 1937, the backtest fits the models to all observations available so far and forecasts the next twelve months. The model with the lowest mean absolute error (MAE) across the 108 forecasts advances to a final comparison with the seasonal baseline on the held-out year, 1939.

| Forecast | Validation MAE | 1939 holdout MAE |
| --- | ---: | ---: |
| Same month last year | 1.466 °C | 0.944 °C |
| Historical mean for each month | 1.046 °C | — |
| Month effects plus a shared linear trend | **1.022 °C** | **0.848 °C** |

Most of the validation gain came from averaging past years. Adding a trend reduced MAE by just **0.024 °C**. A single station and twelve holdout months give limited evidence about performance elsewhere.

Run `Rscript --vanilla forecasting/forecast.R` from the repository root with a standard R installation. The [script](forecast.R) checks that hiding all temperatures after each cutoff leaves its predictions unchanged.
