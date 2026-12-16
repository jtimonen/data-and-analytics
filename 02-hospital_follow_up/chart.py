"""Plot mutually exclusive return outcomes from aggregate discharge counts."""

import argparse
import csv
from pathlib import Path

from matplotlib.figure import Figure

OUTCOMES = {
    "ed_only": "Emergency visit only",
    "both": "Emergency visit and readmission",
    "admission_only": "Readmission only",
    "neither": "Neither recorded",
}


def plot_returns(counts: Path, destination: Path) -> None:
    totals = dict.fromkeys(OUTCOMES, 0)
    locations = set()
    with counts.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file, strict=True)
        expected = ["discharge_location", "discharges", *OUTCOMES]
        if sorted(reader.fieldnames or []) != sorted(expected):
            raise ValueError("Expected discharge counts by location and return outcome")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("Expected one value for each column")
            location = row["discharge_location"]
            if not location or location in locations:
                raise ValueError("Expected one row per discharge location")
            locations.add(location)
            numbers = {key: int(row[key]) for key in OUTCOMES}
            if min(numbers.values()) < 0 or sum(numbers.values()) != int(row["discharges"]):
                raise ValueError("Outcome counts must partition the discharges")
            for key, value in numbers.items():
                totals[key] += value

    n = sum(totals.values())
    if not n:
        raise ValueError("No eligible discharges to plot")
    returned = n - totals["neither"]
    ink, muted = "#163047", "#4F6577"
    fig = Figure(figsize=(10, 4), facecolor="white")
    fig.text(0.04, 0.85, "Hospital returns within 30 days", fontsize=19, weight="bold", color=ink)
    fig.text(0.04, 0.75, f"A return was recorded after {returned:,} of {n:,} discharges home "
             f"({returned/n:.1%}).", fontsize=12, color=muted)

    ax = fig.add_axes([0.04, 0.06, 0.92, 0.51])
    ax.set(xlim=(0, 1), ylim=(-0.5, 3.5))
    ax.set_axis_off()
    for x, label in [(0, "Outcome"), (0.84, "Discharges"), (1, "Share")]:
        ax.text(x, 3.85, label, ha="left" if x == 0 else "right", color=muted, fontsize=10)
    for i, (key, label) in enumerate(OUTCOMES.items()):
        share = totals[key] / n
        y = 3 - i
        color = {"both": "#006B70", "neither": "#A1B4C4"}.get(key, "#35739B")
        ax.text(0, y, label, va="center", color=ink, fontsize=11)
        ax.barh(y, 0.34, left=0.36, height=0.46, color="#EEF3F6")
        ax.barh(y, 0.34 * share, left=0.36, height=0.46, color=color)
        ax.text(0.84, y, f"{totals[key]:,}", ha="right", va="center", fontsize=12, weight="bold", color=ink)
        ax.text(1, y, f"{share:.1%}", ha="right", va="center", fontsize=11, color=muted)
    fig.savefig(destination, dpi=180)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("counts", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    plot_returns(args.counts, args.destination)
