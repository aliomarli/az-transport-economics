"""Figures for the report.

Static PNGs on a light surface. Colours are the first slots of a
contrast-validated categorical palette, assigned to modes in fixed order so a
mode keeps its colour across every figure.
"""

from __future__ import annotations

import logging
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402
from matplotlib.transforms import blended_transform_factory  # noqa: E402

from .config import FIGURES  # noqa: E402

log = logging.getLogger(__name__)

SURFACE = "#ffffff"
INK = "#191919"
INK_SOFT = "#666666"
GRID = "#e4e4e4"

# Fixed slot order: a mode never changes colour between figures.
MODE_COLOR = {
    "bus": "#257de0",
    "metro": "#f47230",
    "taxi": "#00b894",
    "air": "#f2a600",
    "railway": "#ee7fac",
    "sea": "#008a17",
    "road": "#6a4ce2",
}
MODE_LABEL = {
    "bus": "Bus", "metro": "Metro", "taxi": "Taxi", "air": "Air",
    "railway": "Railway", "sea": "Sea", "road": "Road (bus + taxi)",
}
PLOT_ORDER = ["bus", "metro", "taxi", "air", "railway"]

POS = "#257de0"   # volume effect
NEG = "#f47230"   # price effect


def _style(ax, title: str, ylabel: str, subtitle: str = "") -> None:
    ax.set_facecolor(SURFACE)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=INK_SOFT, labelsize=9)
    ax.set_ylabel(ylabel, color=INK_SOFT, fontsize=9)
    full = f"{title}\n{subtitle}" if subtitle else title
    ax.set_title(full, color=INK, fontsize=12, fontweight="bold", loc="left", pad=12)


def _save(fig, name: str, outdir: Path) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    path = outdir / name
    fig.savefig(path, dpi=150, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)
    log.info("wrote %s", path.name)
    return path


def _label_ends(ax, items, min_gap: float = 0.045) -> None:
    """Place end-of-line labels, nudging them apart so they never overlap.

    ``items`` is a list of (x, y, text, colour) in data coordinates. Positions
    are converted to axes fractions, separated by at least ``min_gap``, and
    drawn through a blended transform, so the spacing holds at any dpi, on a
    log axis, and whatever the data range is. Call it after the limits are set.
    """
    if not items:
        return
    to_axes = ax.transAxes.inverted()
    placed = [
        (x, text, color, float(to_axes.transform(ax.transData.transform((x, y)))[1]))
        for x, y, text, color in items
    ]
    placed.sort(key=lambda p: p[3])

    fracs = [p[3] for p in placed]
    for i in range(1, len(fracs)):
        fracs[i] = max(fracs[i], fracs[i - 1] + min_gap)
    overflow = fracs[-1] - 0.99
    if overflow > 0:
        fracs = [f - overflow for f in fracs]

    trans = blended_transform_factory(ax.transData, ax.transAxes)
    for (x, text, color, _), frac in zip(placed, fracs):
        ax.annotate(
            text, xy=(x, frac), xycoords=trans, xytext=(6, 0),
            textcoords="offset points", va="center", ha="left",
            fontsize=9, color=color, fontweight="bold",
        )


def plot_recovery(idx: pd.DataFrame, outdir: Path = FIGURES) -> Path:
    """Passengers indexed to 2019 = 100, by mode."""
    fig, ax = plt.subplots(figsize=(9, 5.2), facecolor=SURFACE)
    labels: list[tuple] = []
    for mode in PLOT_ORDER:
        d = idx[idx["mode"] == mode].sort_values("year")
        if d.empty:
            continue
        ax.plot(d["year"], d["passengers_thousand_index"], linewidth=2,
                color=MODE_COLOR[mode], marker="o", markersize=5,
                markeredgecolor=SURFACE, markeredgewidth=1.5)
        last = d.iloc[-1]
        labels.append((last["year"], last["passengers_thousand_index"],
                       MODE_LABEL[mode], MODE_COLOR[mode]))
    ax.axhline(100, color=INK_SOFT, linewidth=1, linestyle="--")
    ax.annotate("2019 level", xy=(idx["year"].min(), 100), xytext=(0, 6),
                textcoords="offset points", fontsize=8, color=INK_SOFT)
    _style(ax, "Passengers carried, indexed to 2019 = 100",
           "index (2019 = 100)",
           "Air and metro fell furthest in 2020; by 2025 metro is the only mode still below 2019")
    ax.set_xlim(idx["year"].min() - 0.2, idx["year"].max() + 0.9)
    ax.set_xticks(sorted(idx["year"].unique()))
    _label_ends(ax, labels)
    return _save(fig, "fig1_recovery_index.png", outdir)


def plot_decomposition(dec: pd.DataFrame, start: int, end: int,
                       outdir: Path = FIGURES) -> Path:
    """Volume vs price contribution to each mode's revenue change."""
    d = dec[dec["mode"].isin(PLOT_ORDER)].copy()
    d["label"] = d["mode"].map(MODE_LABEL)
    d = d.sort_values("revenue_change")

    fig, ax = plt.subplots(figsize=(9, 5.2), facecolor=SURFACE)
    y = range(len(d))
    h = 0.38
    ax.barh([i + h / 2 for i in y], d["volume_effect"] / 1000, height=h,
            color=POS, label="Volume effect (more passengers)")
    ax.barh([i - h / 2 for i in y], d["price_effect"] / 1000, height=h,
            color=NEG, label="Price effect (higher revenue per passenger)")
    ax.axvline(0, color=INK_SOFT, linewidth=1)
    ax.set_yticks(list(y))
    ax.set_yticklabels(d["label"])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _style(ax, f"What drove the revenue change, {start} to {end}",
           "", "million AZN; the two effects plus their interaction sum to the total change")
    ax.set_xlabel("million AZN", color=INK_SOFT, fontsize=9)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    leg = ax.legend(frameon=False, fontsize=9, loc="lower right")
    for t in leg.get_texts():
        t.set_color(INK)
    return _save(fig, "fig2_revenue_decomposition.png", outdir)


def plot_yield(facts: pd.DataFrame, outdir: Path = FIGURES) -> Path:
    """Implied revenue per passenger, log scale (air and metro differ 1000-fold)."""
    fig, ax = plt.subplots(figsize=(9, 5.2), facecolor=SURFACE)
    labels: list[tuple] = []
    for mode in PLOT_ORDER:
        d = facts[facts["mode"] == mode].sort_values("year")
        if d.empty:
            continue
        ax.plot(d["year"], d["azn_per_passenger"], linewidth=2,
                color=MODE_COLOR[mode], marker="o", markersize=5,
                markeredgecolor=SURFACE, markeredgewidth=1.5)
        last = d.iloc[-1]
        labels.append((last["year"], last["azn_per_passenger"],
                       f"{MODE_LABEL[mode]}  {last['azn_per_passenger']:,.2f}",
                       MODE_COLOR[mode]))
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    _style(ax, "Implied average revenue per passenger",
           "AZN per passenger (log scale)",
           "Operator revenue divided by passengers carried, current prices")
    ax.set_xlim(facts["year"].min() - 0.2, facts["year"].max() + 1.6)
    ax.set_xticks(sorted(facts["year"].unique()))
    _label_ends(ax, labels)
    return _save(fig, "fig3_revenue_yield.png", outdir)


def plot_real_vs_nominal(facts: pd.DataFrame, mode: str = "bus",
                         outdir: Path = FIGURES) -> Path:
    """One mode's yield in current prices against constant prices."""
    d = facts[(facts["mode"] == mode) & facts["real_azn_per_passenger"].notna()]
    d = d.sort_values("year")
    fig, ax = plt.subplots(figsize=(8, 4.8), facecolor=SURFACE)
    ax.plot(d["year"], d["azn_per_passenger"], linewidth=2, color=MODE_COLOR[mode],
            marker="o", markersize=6, markeredgecolor=SURFACE, markeredgewidth=1.5)
    ax.plot(d["year"], d["real_azn_per_passenger"], linewidth=2, color=NEG,
            marker="s", markersize=6, markeredgecolor=SURFACE, markeredgewidth=1.5)
    labels: list[tuple] = []
    if not d.empty:
        last = d.iloc[-1]
        labels = [
            (last["year"], last["azn_per_passenger"], "Current prices", MODE_COLOR[mode]),
            (last["year"], last["real_azn_per_passenger"], "2020 prices", NEG),
        ]
    _style(ax, f"{MODE_LABEL[mode]}: revenue per passenger, current vs constant prices",
           "AZN per passenger",
           "Deflated by consumer price inflation; CPI series ends in 2024")
    ax.set_xlim(d["year"].min() - 0.2, d["year"].max() + 0.9)
    ax.set_xticks(sorted(d["year"].unique()))
    _label_ends(ax, labels)
    return _save(fig, "fig4_real_vs_nominal.png", outdir)


def plot_road_intensity(road: pd.DataFrame, outdir: Path = FIGURES) -> Path:
    """Average trip length and revenue per passenger-km, as small multiples."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), facecolor=SURFACE)
    panels = [
        ("avg_trip_km", "km per passenger", "Average road trip length",
         MODE_COLOR["bus"], "{:,.1f}"),
        ("azn_per_pkm", "AZN per passenger-km", "Revenue per passenger-km",
         MODE_COLOR["taxi"], "{:,.3f}"),
    ]
    for ax, (col, ylab, title, color, fmt) in zip(axes, panels):
        ax.bar(road["year"], road[col], color=color, width=0.62)
        for _, r in road.iterrows():
            ax.annotate(fmt.format(r[col]), xy=(r["year"], r[col]), xytext=(0, 4),
                        textcoords="offset points", ha="center", fontsize=8, color=INK)
        _style(ax, title, ylab)
        ax.set_xticks(road["year"].tolist())
        ax.margins(y=0.18)
    fig.suptitle("Road transport intensity, 2021-2025", color=INK, fontsize=12,
                 fontweight="bold", x=0.009, ha="left", y=1.04)
    fig.tight_layout()
    return _save(fig, "fig5_road_intensity.png", outdir)
