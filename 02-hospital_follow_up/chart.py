"""Local chart of the monthly percentages calculated by trend.sql."""

from datetime import date
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, PercentFormatter


def plot_rates(rows, path: Path) -> None:
    # Leave gaps for absent months and for months with no standardised estimate.
    months = [date.fromisoformat(row.discharge_month + "-01") for row in rows]
    index = {d.year * 12 + d.month - 1: row for d, row in zip(months, rows)}
    axis = range(min(index), max(index) + 1)
    observed = [index[m].observed_pct if m in index else None for m in axis]
    adjusted = [index[m].standardised_pct if m in index else None for m in axis]

    fig = Figure(figsize=(10, 5.2), facecolor="white")
    ax = fig.add_axes([0.09, 0.13, 0.86, 0.60])
    fig.text(0.09, 0.90, "30-day follow-up after hospital discharge",
             fontsize=18, weight="bold", color="#163047")
    fig.text(0.09, 0.835, f"By discharge month  ·  Standardised to the specialty mix in {months[0]:%B %Y}",
             fontsize=11, color="#4F6577")
    ax.plot(axis, observed, color="#B7461D", label="Observed", linewidth=2.4,
            marker="o", markersize=6, markeredgecolor="white")
    ax.plot(axis, adjusted, color="#006B70", label="Standardised", linewidth=2.4,
            linestyle="--", marker="D", markersize=8, markerfacecolor="none", markeredgewidth=1.6)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.035), borderaxespad=0, frameon=False,
              ncols=2, fontsize=11, handlelength=3)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=10, colors="#435669", labelsize=10)
    ax.grid(axis="y", color="#DCE5EB")
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=None))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
    ax.margins(x=0.035, y=0.12)
    n = min(len(axis), 7)
    ticks = [axis[round(i * (len(axis) - 1) / max(1, n - 1))] for i in range(n)]
    ax.set_xticks(ticks, [date(m // 12, m % 12 + 1, 1).strftime("%b %Y") for m in ticks])
    fig.savefig(path, dpi=180)
