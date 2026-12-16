# Forecasting a year of monthly temperatures

How much does a linear trend add to a seasonal forecast? I used [R’s Nottingham Castle series](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/nottem.html), 240 monthly average temperatures from 1920–1939, converted to Celsius.

Starting in December 1929, I forecast the next twelve months together, then added a full year of observations and refit. I selected the lowest mean absolute error (MAE) across 108 forecasts for 1930–1938. Only the selected model and the baseline were scored on 1939.

| Forecast | Validation MAE | 1939 holdout MAE |
| --- | ---: | ---: |
| Same month last year | 1.466 °C | 0.944 °C |
| Historical mean for each month | 1.046 °C | — |
| Month effects plus a shared linear trend | **1.022 °C** | **0.848 °C** |

Most of the validation gain came from averaging past years. Adding a trend reduced MAE by just **0.024 °C**. A single station and twelve holdout months give limited evidence about performance elsewhere.

Run `Rscript --vanilla forecasting/forecast.R` from the repository root with a standard R installation. The [script](forecast.R) checks that hiding all temperatures after each cutoff leaves its predictions unchanged.
