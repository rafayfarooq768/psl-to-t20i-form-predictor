"""Insight 5: the tempo gap (Pakistani vs overseas PSL batters).

Do Pakistani top-order batters change tempo between the PSL and internationals more than overseas
PSL players do when they play for their own countries?

Method
- Top-order batters: median batting position 1-3 in both the PSL and T20Is; >= MIN_BALLS faced in
  each. Pakistani = dim_player.is_pakistani; overseas = everyone else.
- For each player: strike rate and era- and phase-adjusted RAA/100 in each competition, and the
  change from PSL to T20I. RAA compares each ball with the average batter in the same competition,
  year and phase, so the change isn't just "T20Is are lower scoring" or "scoring went up".
- Same-years version: only years in which the player batted in both competitions.
- Middle overs only: anchoring usually shows up there.
- Group difference (Pakistan - overseas) in the average change, with a bootstrap 95% interval
  (players resampled within each group).
- Sensitivity: top 4 instead of top 3; 100 instead of 200 balls.

Present neutrally: roles differ (a batter may be asked to anchor for his country), and the groups
are small.

Usage: python analysis/insight_05_tempo_gap.py
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from toolkit import (BLUE, GRID, INK, INK_2, MIN_BALLS, ORANGE, OUT, SEED, as_of, query, save, style)

N_BOOT = 4000

balls = query("""
select e.batter_id as player_id, e.competition, e.match_year as year, e.phase,
       sum(e.is_ball_faced::int) as balls, sum(e.runs_batter) as runs,
       sum(case when e.is_ball_faced then b.bat_runs_per_ball else 0 end) as expected
from intermediate.int_deliveries_enriched e
join marts.fct_league_baselines b using (competition, match_year, phase)
group by all
""")
players = query("""
with pos as (select player_id, competition, median(batting_position) as p
             from intermediate.int_batting_innings group by all)
select d.player_id, d.player_name, d.is_pakistani, d.t20i_team,
       a.p as psl_pos, b.p as t20i_pos
from marts.dim_player d
join pos a on a.player_id = d.player_id and a.competition = 'psl'
join pos b on b.player_id = d.player_id and b.competition = 't20i'
""")


def per_player(d, same_years=False):
    if same_years:
        yrs = d[d.balls > 0].groupby(["player_id", "year"]).competition.nunique()
        both = yrs[yrs == 2].reset_index()[["player_id", "year"]]
        d = d.merge(both, on=["player_id", "year"])
    g = d.groupby(["player_id", "competition"])[["balls", "runs", "expected"]].sum().unstack("competition")
    g.columns = [f"{c}_{m}" for m, c in g.columns]
    g = g.dropna().reset_index()
    for c in ("psl", "t20i"):
        g[f"{c}_sr"] = 100 * g[f"{c}_runs"] / g[f"{c}_balls"]
        g[f"{c}_raa"] = 100 * (g[f"{c}_runs"] - g[f"{c}_expected"]) / g[f"{c}_balls"]
    g["d_sr"] = g.t20i_sr - g.psl_sr
    g["d_raa"] = g.t20i_raa - g.psl_raa
    return g


def pool(max_pos=3, min_balls=MIN_BALLS, same_years=False, phase=None):
    d = balls if phase is None else balls[balls.phase == phase]
    g = per_player(d, same_years).merge(players, on="player_id")
    return g[(g.psl_pos <= max_pos) & (g.t20i_pos <= max_pos)
             & (g.psl_balls >= min_balls) & (g.t20i_balls >= min_balls)].reset_index(drop=True)


def group_diff(g, col, seed=SEED):
    pk, ov = g[g.is_pakistani][col].to_numpy(), g[~g.is_pakistani][col].to_numpy()
    rng = np.random.default_rng(seed)
    boots = [rng.choice(pk, len(pk)).mean() - rng.choice(ov, len(ov)).mean() for _ in range(N_BOOT)]
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"pak_n": len(pk), "ovs_n": len(ov), "pak": pk.mean(), "ovs": ov.mean(),
            "gap": pk.mean() - ov.mean(), "lo": lo, "hi": hi}


VARIANTS = [
    ("Top 3, all years (main)", dict()),
    ("Top 3, same years only", dict(same_years=True)),
    ("Top 3, middle overs only", dict(phase="middle", min_balls=100)),
    ("Top 4, all years", dict(max_pos=4)),
    ("Top 3, 100+ balls", dict(min_balls=100)),
]
rows = []
for label, kw in VARIANTS:
    g = pool(**kw)
    for col, metric in [("d_sr", "Strike rate change"), ("d_raa", "RAA/100 change (era- and phase-adjusted)")]:
        rows.append({"variant": label, "metric": metric, **group_diff(g, col)})
res = pd.DataFrame(rows)
main = pool()

# ---------------------------------------------------------------- chart: dumbbell

def dumbbell(g):
    g = g.sort_values(["is_pakistani", "d_sr"], ascending=[False, True]).reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(8.4, 0.32 * len(g) + 1.8))
    y = np.arange(len(g))
    colours = np.where(g.is_pakistani, BLUE, ORANGE)
    ax.hlines(y, g.psl_sr, g.t20i_sr, color=colours, linewidth=2, alpha=0.6, zorder=2)
    ax.scatter(g.psl_sr, y, s=46, facecolor="white", edgecolor=colours, linewidth=1.6, zorder=3)
    ax.scatter(g.t20i_sr, y, s=46, color=colours, edgecolor="white", linewidth=1, zorder=4)
    ax.set_yticks(y, [f"{n}  ({t})" for n, t in zip(g.player_name, g.t20i_team)], fontsize=8.5)
    split = g.is_pakistani.sum() - 0.5
    ax.axhline(split, color=GRID, linewidth=1)
    ax.set_ylim(-0.7, len(g) - 0.3)
    ax.set_xlabel("Strike rate")
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    handles = [plt.Line2D([], [], marker="o", linestyle="none", markerfacecolor="white", markeredgecolor=INK_2,
                          markersize=7),
               plt.Line2D([], [], marker="o", linestyle="none", color=INK_2, markersize=7),
               plt.Line2D([], [], color=BLUE, linewidth=3), plt.Line2D([], [], color=ORANGE, linewidth=3)]
    ax.legend(handles, ["PSL", "T20I", "Pakistan", "Overseas"], loc="lower left", bbox_to_anchor=(0, 1.0),
              ncol=4, frameon=False, fontsize=8.5, borderaxespad=0.2)
    style(ax, "The tempo gap: top-order batters, PSL to T20I",
          "Hollow = PSL strike rate, filled = T20I strike rate. Sorted by change within each group",
          legend_above=True)
    return save(fig, "05_tempo_gap.png", f"Batters usually at 1-3 in both, {MIN_BALLS}+ balls in each.")


dumbbell(main)

# ---------------------------------------------------------------- write-up

def res_table(metric):
    d = res[res.metric == metric]
    lines = ["| Variant | Pakistani (n) | Overseas (n) | Difference (Pakistan - overseas) | 95% interval |",
             "|---|---|---|---|---|"]
    for r in d.itertuples():
        lines.append(f"| {r.variant} | {r.pak:+.1f} ({r.pak_n}) | {r.ovs:+.1f} ({r.ovs_n}) | **{r.gap:+.1f}** | "
                     f"{r.lo:+.1f} to {r.hi:+.1f} |")
    return "\n".join(lines)


def player_table(g):
    g = g.sort_values("d_raa")
    lines = ["| Player | Team | PSL SR | T20I SR | Change | RAA/100 PSL | RAA/100 T20I | Change |", "|---|---|---|---|---|---|---|---|"]
    for r in g.itertuples():
        lines.append(f"| {r.player_name} | {r.t20i_team} | {r.psl_sr:.1f} | {r.t20i_sr:.1f} | {r.d_sr:+.1f} | "
                     f"{r.psl_raa:+.1f} | {r.t20i_raa:+.1f} | **{r.d_raa:+.1f}** |")
    return "\n".join(lines)


m_sr = res[(res.variant.str.contains("main")) & (res.metric == "Strike rate change")].iloc[0]
m_raa = res[(res.variant.str.contains("main")) & (res.metric.str.startswith("RAA"))].iloc[0]
mid = res[(res.variant.str.contains("middle")) & (res.metric.str.startswith("RAA"))].iloc[0]
same_sr = res[(res.variant.str.contains("same")) & (res.metric == "Strike rate change")].iloc[0]
top4 = res[(res.variant.str.contains("Top 4")) & (res.metric.str.startswith("RAA"))].iloc[0]
clear = not (m_raa.lo <= 0 <= m_raa.hi)
verdict = ("a clear difference" if clear else
           "a difference we can't separate from chance with groups this small")

md = f"""# Insight 5: The tempo gap (Pakistani vs overseas top-order batters)

*Data to {as_of()}. Generated by `analysis/insight_05_tempo_gap.py`.*

> Roles differ: a batter may be asked to anchor for his country and to attack in a league. The
> groups are small. This shows what changed, not why.

## Headline

From PSL to T20Is, **Pakistani top-order batters' strike rate changes by {m_sr.pak:+.1f}** on average, against
**{m_sr.ovs:+.1f} for overseas top-order batters** playing for their own countries ({m_sr.pak_n} and {m_sr.ovs_n} players).

On the fairer era- and phase-adjusted measure (RAA/100, each competition compared with its own average),
the change is **{m_raa.pak:+.1f} for Pakistani batters and {m_raa.ovs:+.1f} for overseas batters**: a gap of
**{m_raa.gap:+.1f} runs per 100 balls** (95% interval {m_raa.lo:+.1f} to {m_raa.hi:+.1f}), which is {verdict}.

In the **middle overs**, where anchoring usually shows, the adjusted gap is **{mid.gap:+.1f}**
({mid.lo:+.1f} to {mid.hi:+.1f}; {mid.pak_n} Pakistani and {mid.ovs_n} overseas batters with 100+ middle-over balls in each).

**How robust is it?** The gap is largest when only openers and No. 3s in the same years are compared
(strike rate {same_sr.gap:+.1f}, {same_sr.lo:+.1f} to {same_sr.hi:+.1f}), and shrinks to {top4.gap:+.1f} when No. 4s are included.
So there is **a hint that Pakistan's top order slows down more for its country, but it isn't solid**:
it rests on a handful of players (see the player table), and a slightly different definition of
"top order" makes it mostly disappear.

![Tempo gap](05_tempo_gap.png)

## Strike rate change, PSL to T20I

{res_table('Strike rate change')}

## Era- and phase-adjusted change (RAA/100)

{res_table('RAA/100 change (era- and phase-adjusted)')}

## Players (main pool, sorted by adjusted change)

{player_table(main)}

## How to read this
- **Change** = T20I minus PSL. Negative = slower (or further below average) for his country.
- **Strike rate change** includes the fact that T20Is score a bit lower than the PSL (Insight 1).
  **RAA/100 change** removes that, and the year and phase effects, so it's the fairer comparison.
- Most adjusted changes are **positive**: the T20I average includes weaker associate matches, so a
  good top-order batter sits further above it than above the PSL average. Compare the two groups
  with each other, not with zero.
- **Difference** = Pakistani average change minus overseas average change. Negative = Pakistani
  batters slow down more.

## Caveats
- **Small groups** ({m_sr.pak_n} and {m_sr.ovs_n} players): one or two players can move the averages; see the player
  table and the intervals.
- **Roles and instructions:** team plans differ between franchise and country, and between countries.
- **Opposition:** overseas players face different T20I opponents from Pakistan's.
- **Afghanistan matches are missing** from the T20I data (withheld by Cricsheet).
"""
(OUT / "05_tempo_gap.md").write_text(md, encoding="utf-8")
res.to_csv(OUT / "data" / "05_tempo_gap.csv", index=False)
main.to_csv(OUT / "data" / "05_tempo_gap_players.csv", index=False)
print(res.round(2).to_string(index=False))
print(main[["player_name", "t20i_team", "is_pakistani", "psl_sr", "t20i_sr", "d_sr", "psl_raa", "t20i_raa", "d_raa"]]
      .sort_values("d_raa").round(1).to_string(index=False))
