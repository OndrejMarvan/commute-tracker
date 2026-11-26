"""Turn the collected samples into charts and a Markdown summary.

Outputs (in reports/):
    heatmap_to_work.png, heatmap_to_home.png   median minutes, weekday x 10-min slot
    profile_to_work.png, profile_to_home.png   median per weekday + typical band
    classic/*.png                              the same charts in the original
                                               blue + categorical colours
    summary.md                                 best departure times and tables

Usage: python -m commute.analyze
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
REPORT_DIR = ROOT / "reports"

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WORKDAYS = WEEKDAYS[:5]
DIRECTIONS = {
    "to_work": {"label": "Morning, home -> work", "window": ("05:00", "11:00")},
    "to_home": {"label": "Afternoon, work -> home", "window": ("13:00", "21:00")},
}

# Two looks, both rendered on every run:
#   viridis - main charts in reports/ (perceptually uniform, colorblind-friendly;
#             weekday lines sample 0.0-0.85 so none is pale yellow on white)
#   classic - the original look in reports/classic/ (blue heatmap ramp and
#             distinct categorical colours per weekday)
_VIRIDIS = matplotlib.colormaps["viridis"]
THEMES = {
    "viridis": {
        "dir": "",
        "cmap": _VIRIDIS,
        "series": [matplotlib.colors.to_hex(_VIRIDIS(v)) for v in np.linspace(0, 0.85, 5)],
    },
    "classic": {
        "dir": "classic",
        "cmap": LinearSegmentedColormap.from_list(
            "seq_blue",
            ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"],
        ),
        "series": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"],
    },
}
INK, INK_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def load() -> pd.DataFrame:
    files = sorted(DATA_DIR.glob("*.csv"))
    if not files:
        raise SystemExit("No data yet in data/*.csv")
    df = pd.concat((pd.read_csv(f) for f in files), ignore_index=True)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    df["is_holiday"] = df["date"].map(_holiday_lookup(df["date"]))
    return df


def _holiday_lookup(dates: pd.Series):
    try:
        import holidays

        years = sorted({d.year for d in dates})
        pl = holidays.country_holidays("PL", years=years)
        return lambda d: d in pl
    except ImportError:  # analysis still works, holidays just are not filtered
        return lambda d: False


def stats(df: pd.DataFrame) -> pd.DataFrame:
    clean = df[~df["is_holiday"]]
    g = clean.groupby(["direction", "weekday", "slot"])["travel_min"]
    out = g.agg(
        median="median",
        p25=lambda s: s.quantile(0.25),
        p75=lambda s: s.quantile(0.75),
        p90=lambda s: s.quantile(0.90),
        n="count",
    ).reset_index()
    return out


def _style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _out_dir(theme: str) -> Path:
    path = REPORT_DIR / THEMES[theme]["dir"]
    path.mkdir(parents=True, exist_ok=True)
    return path


def _slots(window: tuple[str, str]) -> list[str]:
    start = pd.Timestamp(f"2000-01-01 {window[0]}")
    end = pd.Timestamp(f"2000-01-01 {window[1]}")
    return [t.strftime("%H:%M") for t in pd.date_range(start, end, freq="10min")]


def heatmap(st: pd.DataFrame, direction: str, theme: str = "viridis") -> Path:
    cfg = DIRECTIONS[direction]
    slots = _slots(cfg["window"])
    pivot = (
        st[st["direction"] == direction]
        .pivot(index="weekday", columns="slot", values="median")
        .reindex(index=WEEKDAYS, columns=slots)
    )
    fig, ax = plt.subplots(figsize=(12, 3.6), dpi=150)
    cmap = THEMES[theme]["cmap"].copy()
    cmap.set_bad("#f3f3f3")
    im = ax.imshow(pivot.values, aspect="auto", cmap=cmap)
    ax.set_yticks(range(len(WEEKDAYS)), WEEKDAYS)
    ticks = [i for i, s in enumerate(slots) if s.endswith(":00") or s.endswith(":30")]
    ax.set_xticks(ticks, [slots[i] for i in ticks], rotation=0)
    ax.tick_params(colors=INK_2, labelsize=9, length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    # white gaps between cells
    ax.set_xticks(np.arange(-0.5, len(slots), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(WEEKDAYS), 1), minor=True)
    ax.grid(which="minor", color="#ffffff", linewidth=1.5)
    ax.tick_params(which="minor", length=0)
    cbar = fig.colorbar(im, ax=ax, pad=0.01, fraction=0.03)
    cbar.set_label("median minutes", color=INK_2, fontsize=9)
    cbar.ax.tick_params(colors=INK_2, labelsize=8)
    cbar.outline.set_visible(False)
    ax.set_title(f"{cfg['label']}: median travel time by departure (10-min slots)",
                 loc="left", color=INK, fontsize=11)
    path = _out_dir(theme) / f"heatmap_{direction}.png"
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def profile(st: pd.DataFrame, df: pd.DataFrame, direction: str, theme: str = "viridis") -> Path:
    cfg = DIRECTIONS[direction]
    slots = _slots(cfg["window"])
    x = np.arange(len(slots))
    fig, ax = plt.subplots(figsize=(12, 4.5), dpi=150)
    _style(ax)

    # typical band across all workdays (p25-p75)
    wd = df[(df["direction"] == direction) & df["weekday"].isin(WORKDAYS) & ~df["is_holiday"]]
    band = wd.groupby("slot")["travel_min"].quantile([0.25, 0.75]).unstack().reindex(slots)
    ax.fill_between(x, band[0.25], band[0.75], color="#e7e7e7", linewidth=0,
                    label="Mon-Fri middle 50%")

    for color, day in zip(THEMES[theme]["series"], WORKDAYS):
        s = st[(st["direction"] == direction) & (st["weekday"] == day)].set_index("slot")
        y = s["median"].reindex(slots)
        ax.plot(x, y, color=color, linewidth=2, label=day)

    ticks = [i for i, s in enumerate(slots) if s.endswith(":00") or s.endswith(":30")]
    ax.set_xticks(ticks, [slots[i] for i in ticks])
    ax.set_xlim(0, len(slots) - 1)
    ax.set_ylim(bottom=0)
    ax.set_ylabel("minutes (median)", color=INK_2, fontsize=9)
    ax.set_title(f"{cfg['label']}: travel time by departure, per weekday",
                 loc="left", color=INK, fontsize=11, pad=30)
    ax.legend(frameon=False, ncol=6, fontsize=9, loc="lower left",
              bbox_to_anchor=(0, 1.0), labelcolor=INK_2, borderaxespad=0.3)
    path = _out_dir(theme) / f"profile_{direction}.png"
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


def summary(st: pd.DataFrame, df: pd.DataFrame) -> Path:
    lines = ["# Commute summary", ""]
    lines.append(
        f"Data: {df['date'].min()} to {df['date'].max()}, "
        f"{len(df)} samples, {df['date'].nunique()} days "
        f"(Polish public holidays excluded from stats). Generated {date.today()}."
    )
    lines.append("")
    for direction, cfg in DIRECTIONS.items():
        slots = _slots(cfg["window"])
        lines += [f"## {cfg['label']}", ""]
        lines.append(f"![heatmap](heatmap_{direction}.png)")
        lines.append("")
        lines.append(f"![profile](profile_{direction}.png)")
        lines.append("")
        lines.append(
            f"Original colours: [heatmap](classic/heatmap_{direction}.png), "
            f"[profile](classic/profile_{direction}.png)"
        )
        lines.append("")
        lines.append("| Day | Fastest slot | Median | Slowest slot | Median | p90 at slowest | Samples |")
        lines.append("|---|---|---|---|---|---|---|")
        for day in WEEKDAYS:
            s = st[(st["direction"] == direction) & (st["weekday"] == day) & st["slot"].isin(slots)]
            if s.empty:
                continue
            best = s.loc[s["median"].idxmin()]
            worst = s.loc[s["median"].idxmax()]
            lines.append(
                f"| {day} | {best['slot']} | {best['median']:.0f} min | {worst['slot']} | "
                f"{worst['median']:.0f} min | {worst['p90']:.0f} min | {int(s['n'].sum())} |"
            )
        lines.append("")
    path = REPORT_DIR / "summary.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> None:
    REPORT_DIR.mkdir(exist_ok=True)
    df = load()
    st = stats(df)
    for theme in THEMES:
        for direction in DIRECTIONS:
            heatmap(st, direction, theme)
            profile(st, df, direction, theme)
    print(f"Wrote {summary(st, df)}")


if __name__ == "__main__":
    main()
