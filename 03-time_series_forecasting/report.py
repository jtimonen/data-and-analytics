"""Write the selected forecast and the evidence behind the selection."""

import csv
from datetime import date

from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, StrMethodFormatter

from forecast import MODELS, Forecast


def write_report(folder, title, history, fit: Forecast):
    with (folder / "forecast.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["month", "forecast"])
        writer.writerows((m, f"{p:.12g}") for m, p in zip(fit.months, fit.predictions, strict=True))
    with (folder / "metrics.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["model", "validation_mae", "holdout_mae", "selected"])
        for name in MODELS:
            writer.writerow([name, f"{fit.validation[name]:.10g}", f"{fit.holdout[name]:.10g}",
                             name == fit.selected])
    plot(folder / "forecast.png", title, history, fit)


def plot(path, title, history, fit):
    ink, muted, accent = "#163047", "#4F6577", "#006B70"
    months, values = zip(*history[-48:])
    dates = [date.fromisoformat(m + "-01") for m in [*months, *fit.months]]
    fig = Figure(figsize=(10, 6.4), facecolor="white", layout="none")
    fig.text(0.09, 0.925, title, fontsize=18, weight="bold", color=ink, parse_math=False)
    fig.text(0.09, 0.87, f"Forecast for {dates[48]:%b %Y} – {dates[-1]:%b %Y}    ·    "
             + MODELS[fit.selected], fontsize=11, color=muted)
    ax = fig.add_axes([0.09, 0.40, 0.86, 0.41])
    ax.axvspan(47.5, 60, color="#E5F5F1", zorder=0)
    ax.plot(range(48), values, color=ink, marker="o", markersize=3.0, linewidth=1.6)
    ax.plot(range(47, 60), [values[-1], *fit.predictions], color=accent, linestyle="--",
            marker="D", markerfacecolor="white", markersize=4, markevery=(1, 1))
    ax.set_xlim(-1, 60)
    ax.margins(y=0.18)
    ticks = [0, 12, 24, 36, 48, 59]
    ax.set_xticks(ticks, [dates[i].strftime("%b %Y") for i in ticks])
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.6g}"))
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=9, colors=muted)
    ax.grid(axis="y", color="#DCE5EB")
    ax.set_axisbelow(True)

    def table_row(y, labels, color, weight):
        for x, label in zip((0.09, 0.65, 0.94), labels):
            fig.text(x, y, label, ha="left" if x == 0.09 else "right",
                     fontsize=10.5, color=color, weight=weight)

    table_row(0.265, ("Mean absolute error", "Validation", "Final 12 months"), ink, "bold")
    for i, (name, label) in enumerate(MODELS.items()):
        selected = name == fit.selected
        table_row(0.20 - 0.06 * i,
                  (label, f"{fit.validation[name]:,.4g}", f"{fit.holdout[name]:,.4g}"),
                  accent if selected else muted, "bold" if selected else "normal")
    fig.savefig(path, dpi=165)
