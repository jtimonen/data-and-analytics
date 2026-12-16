# At each December cutoff, predict all twelve months of the next year at once.
series <- datasets::nottem
stopifnot(frequency(series) == 12, all(start(series) == c(1920, 1)),
          all(end(series) == c(1939, 12)))
weather <- data.frame(
  year = as.integer(time(series)),
  month = factor(cycle(series)),
  temp_c = (as.numeric(series) - 32) * 5 / 9
)
stopifnot(all(table(weather$year, weather$month) == 1), !anyNA(weather))

# Each model receives only past temperatures and the next year's calendar.
models <- list(
  seasonal_naive = function(train, calendar) tail(train$temp_c, 12),
  monthly_means = function(train, calendar) {
    as.numeric(tapply(train$temp_c, train$month, mean))
  },
  month_plus_trend = function(train, calendar) {
    fit <- lm(temp_c ~ month + year, data = train)
    predict(fit, newdata = calendar)
  }
)

forecast_year <- function(data, target, candidates) {
  train <- data[data$year < target, ]
  calendar <- data.frame(year = target, month = factor(1:12))
  stopifnot(max(train$year) == target - 1, all(is.finite(train$temp_c)))
  vapply(candidates, function(f) f(train, calendar), numeric(12))
}

score_year <- function(data, target, candidates) {
  forecasts <- forecast_year(data, target, candidates)

  # Masking every outcome from January onward must leave predictions unchanged.
  masked <- data
  masked$temp_c[masked$year >= target] <- NA_real_
  stopifnot(identical(forecasts, forecast_year(masked, target, candidates)))

  actual <- data$temp_c[data$year == target]
  stopifnot(length(actual) == 12, all(is.finite(forecasts)))
  colMeans(abs(forecasts - actual))
}

# All folds contain twelve months, so averaging yearly MAEs weights months equally.
development <- weather[weather$year < 1939, ]
folds <- sapply(1930:1938, function(year) score_year(development, year, models))
colnames(folds) <- 1930:1938
validation <- rowMeans(folds)
winner <- names(which.min(validation))
cat("Validation MAE in degrees Celsius\n")
print(round(cbind(folds, mean = validation), 3))

# Freeze the selection before comparing it with the baseline on the final year.
finalists <- models[unique(c("seasonal_naive", winner))]
holdout <- score_year(weather, 1939, finalists)
cat("Selected model", winner, "\n1939 holdout MAE in degrees Celsius\n")
print(round(holdout, 3))
