"""Shared helpers for the insight scripts: database access, bootstrap intervals, chart style."""
import sys
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.stats import pearsonr, spearmanr  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "cricket.duckdb"
OUT = ROOT / "docs" / "insights"
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "data").mkdir(exist_ok=True)

MIN_BALLS = 200            # ground rule: per competition; sensitivity at 100 and 300
SEED = 42
N_BOOT = 2000

# Chart colours (validated reference palette, light mode)
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
GRID = "#e4e3df"
BLUE = "#2a78d6"           # series 1: players
ORANGE = "#eb6834"         # series 2
GRAY = "#8a8985"           # reference / baseline / "noise"


def query(sql, params=None):
    con = duckdb.connect(str(DB), read_only=True)
    try:
        return con.execute(sql, params or []).df()
    finally:
        con.close()


def as_of():
    return str(query("select max(match_dt)::date::varchar as d from marts.dim_match")["d"][0])


# ---------------------------------------------------------------- statistics

def bootstrap(df, stat, n=N_BOOT, seed=SEED):
    """Resample rows (players) with replacement; return (estimate, lo, hi) for a 95% interval."""
    rng = np.random.default_rng(seed)
    est = stat(df)
    vals = [stat(df.iloc[rng.integers(0, len(df), len(df))]) for _ in range(n)]
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return est, lo, hi


def corr_ci(x, y, n=N_BOOT, seed=SEED):
    """Spearman and Pearson correlations, each with a bootstrap 95% interval."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    rng = np.random.default_rng(seed)
    out = {}
    for name, fn in [("spearman", lambda a, b: spearmanr(a, b)[0]),
                     ("pearson", lambda a, b: pearsonr(a, b)[0])]:
        vals = []
        for _ in range(n):
            idx = rng.integers(0, len(x), len(x))
            vals.append(fn(x[idx], y[idx]))
        out[name] = (fn(x, y), *np.nanpercentile(vals, [2.5, 97.5]))
    return out


def harmonic_weight(a, b):
    """Weight for a player seen in two samples: limited by the smaller one."""
    return 2 * a * b / (a + b)


def weighted_geomean(ratio, weight):
    ratio, weight = np.asarray(ratio, float), np.asarray(weight, float)
    return float(np.exp(np.sum(weight * np.log(ratio)) / np.sum(weight)))


# ---------------------------------------------------------------- charts

def style(ax, title, subtitle=None, legend_above=False):
    fig = ax.figure
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=INK_2, labelsize=9)
    ax.xaxis.label.set_color(INK_2)
    ax.yaxis.label.set_color(INK_2)
    extra = 18 if legend_above else 0       # leave room for a one-row legend under the subtitle
    ax.set_title(title, loc="left", fontsize=13, color=INK, fontweight="bold",
                 pad=(24 if subtitle else 10) + extra)
    if subtitle:
        ax.annotate(subtitle, (0, 1), xycoords="axes fraction", xytext=(0, 6 + extra),
                    textcoords="offset points", fontsize=9.5, color=INK_2, va="bottom")


def save(fig, name, source_note=None, note_y=-0.03):
    note = f"Source: Cricsheet ball-by-ball data to {as_of()}."
    if source_note:
        note += " " + source_note
    fig.text(0.01, note_y, note, fontsize=7.5, color=INK_2, ha="left", va="top")
    path = OUT / name
    fig.savefig(path, dpi=160, facecolor=SURFACE, bbox_inches="tight")
    plt.close(fig)
    return path


def label_points(ax, df, x, y, text, min_gap=5.0, **kw):
    """Direct-label points, skipping any that would sit on top of an already-labelled one."""
    placed = []
    for _, r in df.iterrows():
        px, py = r[x], r[y]
        if any(abs(px - qx) < min_gap and abs(py - qy) < min_gap / 1.5 for qx, qy in placed):
            continue
        placed.append((px, py))
        ax.annotate(r[text], (px, py), xytext=(5, 4), textcoords="offset points",
                    fontsize=8, color=INK, **kw)
