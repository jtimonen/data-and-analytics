# Run from the repository root with Rscript 05_analysis/follow_up.R
library(ggplot2)

counts <- read.csv("02_pyspark/report/follow_up.csv")
stopifnot(
  !anyNA(counts), !anyDuplicated(counts[c("discharge_month", "specialty")]),
  all(counts$followed_up >= 0 & counts$followed_up <= counts$eligible)
)

# Rows are months, columns are specialties. A missing stratum has no known rate.
n <- xtabs(eligible ~ discharge_month + specialty, counts)
y <- xtabs(followed_up ~ discharge_month + specialty, counts)
stopifnot(all(n > 0), identical(rownames(n), sprintf("2025-%02d", 1:6)))

rates <- y / n
mix <- n / rowSums(n)
january <- mix["2025-01", ]
trend <- data.frame(
  month = seq_len(nrow(n)),
  observed = 100 * rowSums(y) / rowSums(n),
  standardised = 100 * drop(rates %*% january),
  cardiology_share = 100 * mix[, "cardiology"]
)
print(trend)

# Keep the editorial claims and the plotted data in sync.
stopifnot(
  all(rowSums(n) == 1000), ncol(n) == 2,
  all(abs(rates[6, ] - rates[1, ] - 0.05) < 1e-8),
  isTRUE(all.equal(trend$observed, seq(74, 64, -2))),
  isTRUE(all.equal(trend$standardised, 74:79))
)

ink <- "#132D43"
muted <- "#425C70"
actual <- "#AD421B"
fixed <- "#016B73"
pct <- function(x) sprintf("%.0f%%", x)
ticks <- seq(65, 80, 5)
june <- c(trend$standardised[6], trend$observed[6])

chart <- ggplot(trend, aes(x = month)) +
  annotate("segment", x = 0.8, xend = 6.05, y = ticks, yend = ticks,
           colour = "#DCE4E9", linewidth = 0.4) +
  annotate("text", x = 0.62, y = ticks, label = pct(ticks), hjust = 1,
           size = 3.8, colour = muted) +
  geom_line(aes(y = standardised), linewidth = 1.15, colour = fixed, linetype = "32") +
  geom_line(aes(y = observed), linewidth = 1.15, colour = actual) +
  geom_point(aes(y = standardised), data = trend[-1, ], size = 3.1, shape = 23, stroke = 1.1,
             fill = "white", colour = fixed) +
  geom_point(aes(y = observed), data = trend[-1, ], size = 3.4, shape = 21, stroke = 0.65,
             fill = actual, colour = "white") +
  annotate("point", x = 1, y = trend$observed[1], colour = ink, size = 3.7) +
  annotate("text", x = 1, y = 76.6, label = pct(trend$observed[1]),
           fontface = "bold", colour = ink, size = 4.7) +
  annotate("text", x = 6.35, y = june + 0.6, label = pct(june),
           hjust = 0, fontface = "bold", size = 6.7, colour = c(fixed, actual)) +
  annotate("text", x = 6.35, y = june - 1.55,
           label = c("At January mix", "Observed"), hjust = 0,
           size = 4, fontface = "bold", colour = c(fixed, actual)) +
  geom_text(aes(y = 60.5, label = month.abb[month]), size = 4, colour = ink) +
  annotate("rect", xmin = 0.15, xmax = 7.72, ymin = 55.8, ymax = 59,
           fill = "#EEF4F7") +
  geom_text(aes(y = 57.4, label = pct(cardiology_share)), size = 4,
            fontface = "bold", colour = ink) +
  annotate("text", x = 6.35, y = 57.4, label = "Cardiology share",
           hjust = 0, size = 3.6, colour = muted) +
  coord_cartesian(xlim = c(0.15, 7.72), ylim = c(55.8, 81.4), expand = FALSE) +
  labs(
    title = "30-day follow-up fell overall but rose in both specialties",
    subtitle = "Share of home discharges with a recorded outpatient visit in the same specialty",
    caption = "Fictional data    ·    January–June 2025    ·    1,000 eligible home discharges per month"
  ) +
  theme_void(base_family = "sans") +
  theme(
    plot.title = element_text(colour = ink, size = 18, face = "bold", hjust = 0),
    plot.subtitle = element_text(colour = muted, size = 11.5, hjust = 0,
                                 margin = margin(t = 5, b = 11)),
    plot.caption = element_text(colour = muted, size = 10, hjust = 0,
                                margin = margin(t = 10)),
    plot.margin = margin(15, 18, 12, 18)
  )

ggsave("05_analysis/follow_up.png", plot = chart, device = ragg::agg_png,
       width = 9, height = 4.8, dpi = 192, bg = "white")
