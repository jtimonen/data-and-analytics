# Rscript --vanilla 03-time_series_forecasting/forecast.R history.csv > forecast.csv
read_history <- function(path) {
  history <- read.csv(path, colClasses = c(month = "character"))
  if (!all(c("month", "value") %in% names(history)) ||
      !is.numeric(history$value) || any(!is.finite(history$value)) ||
      anyNA(history$month) || any(!grepl("^[0-9]{4}-(0[1-9]|1[0-2])$", history$month))) {
    stop("Expected month (YYYY-MM) and numeric value columns.")
  }
  history[order(history$month), c("month", "value")]
}

# All models see the same training rows and only the future calendar.
models <- list(
  seasonal_naive = function(train, future) tail(train$value, 12),
  monthly_means = function(train, future) {
    means <- tapply(train$value, train$season, mean)
    means[as.character(future$season)]
  },
  month_plus_trend = function(train, future) {
    predict(lm(value ~ season + period, data = train), newdata = future)
  }
)

predict_year <- function(history, calendar, cutoff, candidates) {
  train <- calendar[seq_len(cutoff), ]
  train$value <- history$value[seq_len(cutoff)]
  future <- calendar[cutoff + seq_len(12), ]
  vapply(candidates, function(f) f(train, future), numeric(12))
}

score_year <- function(history, calendar, cutoff, candidates) {
  predicted <- predict_year(history, calendar, cutoff, candidates)

  # Check that hiding every later observation leaves predictions unchanged.
  masked <- history
  masked$value[seq_len(nrow(history)) > cutoff] <- NA
  stopifnot(identical(predicted, predict_year(masked, calendar, cutoff, candidates)))

  actual <- history$value[cutoff + seq_len(12)]
  colMeans(abs(predicted - actual))
}

forecast <- function(history) {
  n <- nrow(history)
  if (n < 48) stop("Need 48 months for training, validation and a final holdout.")
  dates <- seq(as.Date(paste0(history$month[1], "-01")), by = "month", length.out = n + 12)
  months <- format(dates, "%Y-%m")
  if (!identical(months[seq_len(n)], history$month)) {
    stop("Supply exactly one observation per consecutive month.")
  }
  calendar <- data.frame(period = seq_along(dates), season = factor(format(dates, "%m")))

  # Reserve the last year. Backtest up to nine earlier years, with at least
  # two years of training before the first forecast.
  cutoffs <- rev(head(seq(n - 24, 24, by = -12), 9))
  errors <- vapply(cutoffs, function(i) score_year(history, calendar, i, models),
                   numeric(length(models)))
  validation <- rowMeans(errors)
  winner <- names(which.min(validation))

  # Keep the holdout independent of model selection, then refit on all rows.
  finalists <- models[unique(c("seasonal_naive", winner))]
  holdout <- score_year(history, calendar, n - 12, finalists)
  scores <- cbind(validation_MAE = validation, holdout_MAE = holdout[names(models)])
  message(paste(capture.output(print(round(scores, 3), na.print = "-")), collapse = "\n"))
  message("Selected model is ", winner)
  prediction <- predict_year(history, calendar, n, models[winner])
  list(values = data.frame(month = tail(months, 12), forecast = prediction[, 1]),
       model = winner, validation = validation[winner], holdout = holdout[winner])
}

plot_forecast <- function(history, fit, file, title) {
  library(ggplot2)
  # Plot four recent seasonal cycles. Training still uses the entire series.
  past <- tail(history, 48)
  x <- data.frame(i = 1:60, month = c(past$month, fit$values$month),
                  value = c(past$value, fit$values$forecast))
  stamp <- format(as.Date(paste0(x$month, "-01")), "%b %Y")
  ticks <- c(seq(1, 49, 12), 60)
  number <- function(v) format(signif(v, 4), trim = TRUE, big.mark = ",", scientific = 4)
  subtitle <- paste("Monthly average   ·  ", number(mean(tail(past$value, 12))),
                    "over the last 12 months   ·  ", number(mean(fit$values$forecast)),
                    "forecast for the next 12")
  method <- switch(fit$model, seasonal_naive = "Same month last year",
                   monthly_means = "Historical monthly means",
                   month_plus_trend = "Monthly effects and a linear trend")
  caption <- paste(method, "   ·   Validation MAE", number(fit$validation),
                   "   ·   Holdout MAE", number(fit$holdout))

  ink <- "#173650"
  muted <- "#4A6073"
  accent <- "#006D67"
  chart <- ggplot(x, aes(i, value)) +
    annotate("rect", xmin = 48.5, xmax = Inf, ymin = -Inf, ymax = Inf, fill = "#E6F5F2") +
    geom_vline(xintercept = 48.5, colour = "#A3CBC7", linewidth = 0.4) +
    geom_line(data = x[1:48, ], colour = ink, linewidth = 0.9) +
    geom_point(data = x[1:48, ], colour = ink, size = 1.8) +
    geom_line(data = x[48:60, ], colour = accent, linetype = "42", linewidth = 1) +
    geom_point(data = x[49:60, ], colour = accent, fill = "white",
               shape = 23, size = 2.7, stroke = 1) +
    annotate("text", x = c(1, 49), y = Inf, label = c("Observed", "Forecast"),
             colour = c(ink, accent), hjust = 0, vjust = 1.8, size = 4, fontface = "bold") +
    scale_x_continuous(breaks = ticks, labels = stamp[ticks],
                       expand = expansion(add = c(0.7, 1.9))) +
    scale_y_continuous(labels = number, expand = expansion(mult = c(0.08, 0.22))) +
    labs(title = title, subtitle = subtitle, caption = caption, x = NULL, y = NULL) +
    theme_minimal(base_size = 12) +
    theme(panel.grid.minor = element_blank(), panel.grid.major.x = element_blank(),
          panel.grid.major.y = element_line(colour = "#DCE4E9"),
          axis.text = element_text(colour = muted, size = 10.5),
          plot.title.position = "plot", plot.caption.position = "plot",
          plot.title = element_text(size = 20, face = "bold", colour = ink),
          plot.subtitle = element_text(colour = muted, margin = margin(6, 0, 14, 0)),
          plot.caption = element_text(colour = muted, hjust = 0, margin = margin(t = 12)),
          plot.margin = margin(16, 23, 14, 18))
  ggsave(file, plot = chart, device = ragg::agg_png, width = 10, height = 5, dpi = 160, bg = "white")
}

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 1 || length(args) > 3 ||
    (length(args) >= 2 && !grepl("\\.png$", args[2], ignore.case = TRUE))) {
  stop("Supply a monthly CSV, then optionally an output PNG path and chart title.")
}
history <- read_history(args[1])
fit <- forecast(history)
if (length(args) >= 2) {
  title <- if (length(args) == 3) args[3] else "Monthly forecast"
  plot_forecast(history, fit, args[2], title)
}
write.csv(fit$values, row.names = FALSE)
