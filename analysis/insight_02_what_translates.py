"""Insight 2: what actually translates from the PSL to T20Is, and what's noise?

Question: if we rank players by a PSL stat, does the T20I ranking come out in the same order?

Method
- Qualified players: >= MIN_BALLS faced (batters) or bowled (bowlers) in both competitions.
- For each stat, Spearman rank correlation between the PSL value and the T20I value, with a
  bootstrap 95% interval (resampling players). Pearson is reported too.
- Repeated with T20Is against full members only (does the PSL predict better once weak opposition
  is removed?).
- "Noise" = the 95% interval includes 0: we can't tell the stat from no link at all.
- Sensitivity: minimum samples of 100 and 300 balls.

Usage: python analysis/insight_02_what_translates.py
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from toolkit import (BLUE, GRAY, GRID, INK, INK_2, MIN_BALLS, OUT, as_of, corr_ci, query, save, style)

BAT = {   # label -> stat column suffix (psl_<x>, t20i_<x>, t20i_fm_<x>)
    "Strike rate": "sr",
    "Boundary %": "boundary_pct",
    "Dot-ball % (faced)": "dot_pct_faced",
    "Balls per boundary": "balls_per_boundary",
    "Batting average": "batting_avg",
    "Runs above average /100 balls (era-adjusted)": "raa_per_100",
}
BOWL = {
    "Economy": "economy",
    "Dot-ball % (bowled)": "dot_pct_bowled",
    "Extras per 100 balls": "extras_per_100",
    "Bowling strike rate (balls per wicket)": "bowling_sr",
    "Bowling average": "bowling_avg",
    "Runs saved /24 balls (era-adjusted)": "runs_saved_per_24",
}

df = query("select * from marts.mart_psl_vs_t20i")


def correlations(min_balls):
    rows = []
    for side, stats, balls in [("Batting", BAT, "balls_faced"), ("Bowling", BOWL, "balls_bowled")]:
        for opp, prefix in [("All T20Is", "t20i"), ("Full members only", "t20i_fm")]:
            q = df[(df[f"psl_{balls}"] >= min_balls) & (df[f"{prefix}_{balls}"] >= min_balls)]
            for label, col in stats.items():
                d = q[[f"psl_{col}", f"{prefix}_{col}"]].dropna()
                c = corr_ci(d.iloc[:, 0], d.iloc[:, 1])
                rows.append({"side": side, "opposition": opp, "stat": label, "col": col, "players": len(d),
                             "spearman": c["spearman"][0], "lo": c["spearman"][1], "hi": c["spearman"][2],
                             "pearson": c["pearson"][0], "p_lo": c["pearson"][1], "p_hi": c["pearson"][2]})
    out = pd.DataFrame(rows)
    out["noise"] = out.lo <= 0
    return out


res = correlations(MIN_BALLS)
sens = {n: correlations(n) for n in (100, 300)}

# ---------------------------------------------------------------- chart

def chart(res):
    fig, axes = plt.subplots(2, 1, figsize=(8.8, 7.6), sharex=True,
                             gridspec_kw={"height_ratios": [len(BAT), len(BOWL)], "hspace": 0.32})
    for ax, side in zip(axes, ["Batting", "Bowling"]):
        a = res[(res.side == side) & (res.opposition == "All T20Is")].sort_values("spearman").reset_index(drop=True)
        f = res[(res.side == side) & (res.opposition == "Full members only")].set_index("stat").loc[a.stat]
        y = np.arange(len(a))
        colours = [GRAY if n else BLUE for n in a.noise]
        ax.axvline(0, color=INK_2, linewidth=1, zorder=1)
        ax.hlines(y, a.lo, a.hi, color=colours, linewidth=2.5, zorder=2)
        ax.scatter(a.spearman, y, s=70, color=colours, edgecolor="white", linewidth=1.5, zorder=4)
        ax.scatter(f.spearman.values, y, s=44, facecolor="white", edgecolor=INK_2, linewidth=1.4, zorder=3)
        for yi, v, hi in zip(y, a.spearman, a.hi):
            ax.text(max(hi, f.spearman.values[yi]) + 0.02, yi, f"{v:.2f}", va="center", fontsize=9,
                    color=INK, fontweight="bold")
        ax.set_yticks(y, a.stat)
        ax.set_ylim(-0.6, len(a) - 0.4)
        ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
        ax.tick_params(colors=INK_2, labelsize=9)
        n = int(a.players.max())
        ax.set_title(f"{side} ({n} players)", loc="left", fontsize=10.5, color=INK, fontweight="bold")
    axes[1].set_xlim(-0.45, 1.0)
    axes[1].set_xlabel("Rank correlation, PSL vs T20I  (0 = no link, 1 = same order)", color=INK_2)
    handles = [plt.Line2D([], [], marker="o", color=BLUE, markersize=8, linewidth=2.5),
               plt.Line2D([], [], marker="o", color=GRAY, markersize=8, linewidth=2.5),
               plt.Line2D([], [], marker="o", linestyle="none", markerfacecolor="white",
                          markeredgecolor=INK_2, markersize=7)]
    fig.legend(handles, ["Translates (95% interval above 0)", "Noise (interval includes 0)",
                         "T20Is vs full members only"],
               loc="upper left", bbox_to_anchor=(0.0, 0.955), ncol=3, frameon=False, fontsize=8.5)
    fig.patch.set_facecolor("#fcfcfb")
    for ax in axes:
        ax.set_facecolor("#fcfcfb")
    fig.text(0.0, 1.0, "Which PSL numbers carry over to T20Is?", fontsize=13, fontweight="bold",
             color=INK, va="top")
    fig.text(0.0, 0.975, "If you rank players by a PSL stat, how closely does the T20I ranking follow?",
             fontsize=9.5, color=INK_2, va="top")
    fig.subplots_adjust(top=0.875)
    return save(fig, "02_what_translates.png", "Players with 200+ balls in both. Spearman correlation, "
                                              "bootstrap 95% intervals.")


chart(res)

# ---------------------------------------------------------------- write-up

def table(side):
    a = res[(res.side == side) & (res.opposition == "All T20Is")].sort_values("spearman", ascending=False)
    f = res[(res.side == side) & (res.opposition == "Full members only")].set_index("stat")
    lines = ["| Stat | Rank correlation (all T20Is) | 95% interval | Verdict | vs full members only | Pearson |",
             "|---|---|---|---|---|---|"]
    for r in a.itertuples():
        verdict = "noise" if r.noise else ("strong" if r.spearman >= 0.5 else "moderate" if r.spearman >= 0.3 else "weak")
        lines.append(f"| {r.stat} | **{r.spearman:.2f}** | {r.lo:.2f} to {r.hi:.2f} | {verdict} | "
                     f"{f.loc[r.stat, 'spearman']:.2f} | {r.pearson:.2f} |")
    return "\n".join(lines)


def sens_table():
    lines = ["| Stat | 100+ balls | 200+ balls | 300+ balls |", "|---|---|---|---|"]
    for side in ["Batting", "Bowling"]:
        base = res[(res.side == side) & (res.opposition == "All T20Is")].sort_values("spearman", ascending=False)
        for r in base.itertuples():
            vals = []
            for d in (sens[100], res, sens[300]):
                x = d[(d.side == side) & (d.opposition == "All T20Is") & (d.stat == r.stat)].iloc[0]
                vals.append(f"{x.spearman:.2f} (n={x.players})")
            lines.append(f"| {r.stat} | " + " | ".join(vals) + " |")
    return "\n".join(lines)


allt = res[res.opposition == "All T20Is"]
bat, bowl = allt[allt.side == "Batting"].set_index("stat"), allt[allt.side == "Bowling"].set_index("stat")
best_bat, worst_bat = bat.spearman.idxmax(), bat.spearman.idxmin()
best_bowl, worst_bowl = bowl.spearman.idxmax(), bowl.spearman.idxmin()
fm = res[res.opposition == "Full members only"].set_index(["side", "stat"]).spearman
gain = (fm - allt.set_index(["side", "stat"]).spearman)
noise_list = ", ".join(allt[allt.noise].stat) or "none"

md = f"""# Insight 2: What carries over from the PSL to T20Is, and what's noise?

*Data to {as_of()}. Generated by `analysis/insight_02_what_translates.py`.*

## Headline

**Batting carries over well across the board.** Every batting stat has a rank correlation of
about {bat.spearman.min():.2f}-{bat.spearman.max():.2f} between PSL and T20I careers. The best is **{best_bat.lower()}**
({bat.loc[best_bat, 'spearman']:.2f}): batters who rotate the strike and rarely get stuck in the PSL do the same for their
country.

**Bowling splits in two.** What a bowler **controls** carries over: **{best_bowl.lower()}**
({bowl.loc[best_bowl, 'spearman']:.2f}, the strongest link in the whole study), economy ({bowl.loc['Economy', 'spearman']:.2f}) and dot-ball %
({bowl.loc['Dot-ball % (bowled)', 'spearman']:.2f}). What depends on **wickets** carries over weakly or not at all: bowling strike
rate ({bowl.loc['Bowling strike rate (balls per wicket)', 'spearman']:.2f}) and **bowling average ({bowl.loc['Bowling average', 'spearman']:.2f}, which we can't tell apart from no
link)**.

**For selectors:** judge PSL bowlers by economy, dot balls and discipline, not by wicket tallies or
bowling average.

![What translates](02_what_translates.png)

## Batting

{table('Batting')}

## Bowling

{table('Bowling')}

## Does the PSL predict better against strong teams only?

Average change in correlation when T20Is against associate nations are removed:
batting {gain.loc['Batting'].mean():+.2f}, bowling {gain.loc['Bowling'].mean():+.2f}. **It makes almost no
difference**: PSL form predicts performance against the top teams about as well as it predicts the
whole T20I record. (Insight 6 looks at weak-opposition inflation player by player.)

## How to read this
- **Rank correlation (Spearman):** 1 = the PSL order and the T20I order are the same; 0 = the PSL
  order tells you nothing about the T20I order. Above 0.5 is strong for sports data; 0.3-0.5
  moderate.
- **95% interval:** the range we're fairly sure the true value is in, from 2,000 bootstrap resamples
  of players. With only {int(bat.players.max())} batters and {int(bowl.players.max())} bowlers, the intervals are wide, so small
  differences between stats are not meaningful.
- **Pearson** measures straight-line agreement on the actual values; it is shown for completeness and
  is more affected by outliers.

## Links with Insight 3 (and a surprise)
Insight 3 found that batting average and wicket-taking need many seasons before they reflect skill
more than luck. **For bowlers that fits:** wicket-based stats carry over worst here too.

**For batting average it doesn't**, and the reason is useful. Insight 3 asks about one or two
seasons; here every player has 200+ balls in both competitions, and most have whole careers, which is
enough for the luck to even out. Average also follows **batting position**, which usually stays the
same for club and country: openers and No. 3s make bigger scores than finishers who come in for the
last few overs. So a long PSL career average does carry over, but **one season's average still
doesn't mean much** (Insight 3).

## Sensitivity to the minimum sample

{sens_table()}

## Caveats
- **Selection bias (range restriction):** only players good enough to be picked have T20I numbers,
  so the group is more alike than all PSL players. This makes every correlation **smaller** than it
  would be across all players, so these figures understate how well PSL form carries over.
- **Small samples:** see the interval widths.
- **Roles change:** a PSL finisher may bat in the top order for his country, which changes strike
  rate and average for reasons that have nothing to do with skill.
- **Afghanistan matches are missing** from the T20I data (withheld by Cricsheet).
"""
(OUT / "02_what_translates.md").write_text(md, encoding="utf-8")
res.to_csv(OUT / "data" / "02_what_translates.csv", index=False)
print(res[["side", "opposition", "stat", "players", "spearman", "lo", "hi", "pearson", "noise"]].round(2).to_string(index=False))
for n, d in sens.items():
    print(n, d[d.opposition == "All T20Is"][["stat", "players", "spearman"]].round(2).to_string(index=False))
