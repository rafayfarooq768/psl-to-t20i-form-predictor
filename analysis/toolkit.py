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


def label_points(ax, df, x, y, text, fontsize=8, **_ignored):
    """Direct-label points without overlaps: try a few positions around each point (in screen
    space) and skip a label only if none of them is free. Rows earlier in df get priority."""
    fig = ax.figure
    fig.canvas.draw()                      # fix axis limits so data->pixel transforms are final
    to_px = ax.transData.transform
    char_w, line_h = fontsize * 0.58 * fig.dpi / 72, fontsize * 1.25 * fig.dpi / 72
    offsets = [(5, 4, "left"), (5, -12, "left"), (-5, 4, "right"), (-5, -12, "right"), (5, 14, "left")]
    pts = [tuple(to_px((r[x], r[y]))) for _, r in df.iterrows()]
    boxes = []
    for (_, r), (px, py) in zip(df.iterrows(), pts):
        w = char_w * len(str(r[text]))
        for dx, dy, ha in offsets:
            ox, oy = dx * fig.dpi / 72, dy * fig.dpi / 72
            x0 = px + ox if ha == "left" else px + ox - w
            box = (x0, py + oy, x0 + w, py + oy + line_h)
            clash = any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in boxes)
            if not clash:
                boxes.append(box)
                ax.annotate(r[text], (r[x], r[y]), xytext=(dx, dy), textcoords="offset points",
                            fontsize=fontsize, color=INK, ha=ha)
                break
