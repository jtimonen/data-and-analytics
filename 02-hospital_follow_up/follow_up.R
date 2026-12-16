# Rscript 02-hospital_follow_up/follow_up.R counts.csv rates.png > rates.csv
library(ggplot2)

read_counts <- function(path) {
  counts <- read.csv(path, check.names = FALSE, colClasses = c(specialty = "character"))
  fields <- c("discharge_month", "specialty", "eligible", "followed_up")
  if (!setequal(names(counts), fields) || length(names(counts)) != length(fields)) {
    stop("Expected columns ", paste(fields, collapse = ", "))
  }
  if (!nrow(counts) || anyNA(counts) || any(!nzchar(trimws(counts$specialty))) ||
      any(!grepl("^[0-9]{4}-(0[1-9]|1[0-2])$", counts$discharge_month)) ||
      anyDuplicated(counts[c("discharge_month", "specialty")])) {
    stop("Supply one complete row per month (YYYY-MM) and specialty.")
  }
  for (x in counts[c("eligible", "followed_up")]) {
    if (!is.numeric(x) || any(!is.finite(x)) || any(x != floor(x))) {
      stop("Counts must be whole numbers.")
    }
  }
  if (any(counts$eligible <= 0)) stop("Each supplied row needs a positive denominator.")
  if (any(counts$followed_up < 0 | counts$followed_up > counts$eligible)) {
    stop("Follow-up counts must be between zero and the eligible count.")
  }
  counts
}

standardise <- function(counts) {
  # Months form rows, specialties form columns. Missing cells have unknown rates.
  n <- xtabs(eligible ~ discharge_month + specialty, counts)
  y <- xtabs(followed_up ~ discharge_month + specialty, counts)
  reference <- n[1, ] > 0
  rates <- y[, reference, drop = FALSE] / n[, reference, drop = FALSE]
  weights <- n[1, reference] / sum(n[1, ])
  adjusted <- drop(rates %*% weights)
  adjusted[is.nan(adjusted)] <- NA_real_
  data.frame(
    month = rownames(n),
    observed = 100 * rowSums(y) / rowSums(n),
    standardised = 100 * adjusted
  )
}

plot_rates <- function(trend) {
  trend$date <- as.Date(paste0(trend$month, "-01"))
  ticks <- round(seq(1, nrow(trend), length.out = min(nrow(trend), 7)))
  lines <- if (nrow(trend) > 1) list(
    geom_line(aes(y = observed, colour = "Observed"), linewidth = 1),
    geom_line(aes(y = standardised, colour = "Standardised"), linewidth = 1, linetype = "32", na.rm = TRUE)
  )
  ggplot(trend, aes(x = date)) + lines +
    geom_point(aes(y = observed, colour = "Observed"), size = 2) +
    geom_point(aes(y = standardised, colour = "Standardised"), size = 2, shape = 5, na.rm = TRUE) +
    scale_colour_manual(values = c(Observed = "#AD421B", Standardised = "#016B73")) +
    scale_x_date(breaks = trend$date[ticks], date_labels = "%b %Y") +
    scale_y_continuous(labels = function(x) paste0(x, "%")) +
    labs(title = "Monthly follow-up rates", x = NULL, y = NULL, colour = NULL,
         subtitle = paste("Standardised to the specialty mix in", trend$month[1])) +
    theme_minimal(base_size = 13) +
    theme(legend.position = "top", panel.grid.minor = element_blank(),
          plot.title = element_text(colour = "#132D43", face = "bold"))
}

args <- commandArgs(trailingOnly = TRUE)
if (length(args) != 2 || !grepl("\\.png$", args[2], ignore.case = TRUE)) {
  stop("Supply the monthly CSV and an output PNG path.")
}
result <- standardise(read_counts(args[1]))
ggsave(args[2], plot = plot_rates(result), device = ragg::agg_png,
       width = 9, height = 4.8, dpi = 192, bg = "white")
write.csv(result, row.names = FALSE)
