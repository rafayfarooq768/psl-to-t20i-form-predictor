"""Insight 1: the PSL "exchange rate".

If a batter strikes at 150 in the PSL, what should we expect from them in T20Is?
(And the same question for a bowler's economy.)

Method
- Players qualified in both competitions (>= MIN_BALLS faced, or bowled, in each).
- Per player: ratio = T20I runs per ball / PSL runs per ball.
- Exchange rate = weighted geometric mean of the ratios. Each player is weighted by the harmonic
  mean of their two ball counts, so a player with lots of PSL balls but few T20I balls doesn't
  dominate. A geometric mean is used because ratios are multiplicative (x2 and x0.5 cancel).
- 95% intervals: bootstrap over players.
- Variants: same calendar years only (removes the era effect), T20Is against full members only,
  each phase separately, and thresholds of 100/200/300 balls.
- League-wide comparison: all T20I balls vs all PSL balls in the PSL years (2016 on).

Usage: python analysis/insight_01_exchange_rate.py
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from toolkit import (BLUE, GRAY, GRID, INK, INK_2, MIN_BALLS, OUT, as_of, bootstrap,
                     harmonic_weight, label_points, query, save, style, weighted_geomean)

PHASE_MIN = 100   # balls per phase in each competition

# ---------------------------------------------------------------- data

bat = query("""
    select batter_id as player_id, competition, match_year as year, phase,
           bowling_team_is_full_member as fm,
           sum(is_ball_faced::int) as balls, sum(runs_batter) as runs
    from intermediate.int_deliveries_enriched
    group by all
""")
bowl = query("""
    select bowler_id as player_id, competition, match_year as year, phase,
           batting_team_is_full_member as fm,
           sum(is_legal_ball::int) as balls, sum(runs_conceded) as runs
    from intermediate.int_deliveries_enriched
    group by all
""")
names = query("select player_id, player_name, t20i_team from marts.dim_player")
PSL_START = int(bat.loc[bat.competition == "psl", "year"].min())


def per_player(df, min_balls, t20i_filter=None, same_years=False):
    """One row per player: PSL and T20I balls/runs, ratio and weight."""
    d = df.copy()
    if t20i_filter is not None:
        d = d[(d.competition == "psl") | t20i_filter(d)]
    if same_years:
        yrs = d[d.balls > 0].groupby(["player_id", "year"]).competition.nunique()
        both = yrs[yrs == 2].reset_index()[["player_id", "year"]]
        d = d.merge(both, on=["player_id", "year"])
    g = d.groupby(["player_id", "competition"])[["balls", "runs"]].sum().unstack("competition")
    g.columns = [f"{c}_{m}" for m, c in g.columns]
    g = g.dropna()
    g = g[(g.psl_balls >= min_balls) & (g.t20i_balls >= min_balls)].copy()
    g["psl_rpb"] = g.psl_runs / g.psl_balls
    g["t20i_rpb"] = g.t20i_runs / g.t20i_balls
    g["ratio"] = g.t20i_rpb / g.psl_rpb
    g["w"] = harmonic_weight(g.psl_balls, g.t20i_balls)
    return g.reset_index()


def rate(g):
    return weighted_geomean(g.ratio, g.w) if len(g) else np.nan


def league_ratio(df, t20i_filter=None, phase=None):
    d = df[df.year >= PSL_START]
    if phase:
        d = d[d.phase == phase]
    psl = d[d.competition == "psl"]
    t = d[d.competition == "t20i"]
    if t20i_filter is not None:
        t = t[t20i_filter(t)]
    return (t.runs.sum() / t.balls.sum()) / (psl.runs.sum() / psl.balls.sum())


def fm_only(d):
    return (d.competition == "t20i") & d.fm


def row(label, g, league=None):
    est, lo, hi = bootstrap(g, rate) if len(g) >= 10 else (rate(g), np.nan, np.nan)
    return {"variant": label, "players": len(g), "rate": est, "lo": lo, "hi": hi, "league": league}


def run(df):
    rows = [
        row("All T20Is", per_player(df, MIN_BALLS), league_ratio(df)),
        row("Same calendar years only", per_player(df, MIN_BALLS, same_years=True)),
        row("T20Is vs full members only", per_player(df, MIN_BALLS, fm_only), league_ratio(df, fm_only)),
    ]
    for ph in ["powerplay", "middle", "death"]:
        rows.append(row(f"{ph.capitalize()} overs",
                        per_player(df[df.phase == ph], PHASE_MIN), league_ratio(df, phase=ph)))
    sens = [row(f">= {n} balls each", per_player(df, n)) for n in (100, 200, 300)]
    return pd.DataFrame(rows), pd.DataFrame(sens)


bat_res, bat_sens = run(bat)
bowl_res, bowl_sens = run(bowl)
bat_players = per_player(bat, MIN_BALLS).merge(names, on="player_id")
bowl_players = per_player(bowl, MIN_BALLS).merge(names, on="player_id")

# ---------------------------------------------------------------- charts

def converter_chart(res, title, subtitle, fname, metric_word):
    res = res.iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    y = np.arange(len(res))
    pct, lo, hi = res.rate * 100, res.lo * 100, res.hi * 100
    ax.axvline(100, color=INK_2, linewidth=1, linestyle=(0, (3, 3)), zorder=1)
    ax.hlines(y, lo, hi, color=BLUE, linewidth=2.5, zorder=2)
    players = ax.scatter(pct, y, s=70, color=BLUE, edgecolor="white", linewidth=1.5, zorder=4)
    has_league = res.league.notna()
    league = ax.scatter(res.league[has_league] * 100, y[has_league], marker="D", s=46, color="white",
                        edgecolor=GRAY, linewidth=1.6, zorder=3)
    for yi, p, h, lg in zip(y, pct, hi, res.league * 100):
        right = np.nanmax([p, h, lg])
        ax.text(right + 0.8, yi, f"{p:.0f}%", va="center", fontsize=9.5,
                color=INK, fontweight="bold")
    ax.set_yticks(y, [f"{v}  (n={n})" for v, n in zip(res.variant, res.players)])
    ax.set_ylim(-0.7, len(res) - 0.3)
    lo_x = min(np.nanmin(lo), np.nanmin(res.league * 100)) - 3
    hi_x = max(np.nanmax(hi), 100) + 6
    ax.set_xlim(lo_x, hi_x)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xlabel(f"T20I {metric_word} as % of PSL {metric_word}  (dashed line = no change)")
    ax.grid(axis="x", color=GRID, linewidth=0.8, zorder=0)
    ax.legend([players, league], ["Qualified players, with 95% interval", "Whole league, 2016 on"],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=8.5,
              borderaxespad=0.2)
    style(ax, title, subtitle, legend_above=True)
    return save(fig, fname, "Players with 200+ balls in both (100+ per phase).")


def scatter_chart(players, res_rate, fname):
    fig, ax = plt.subplots(figsize=(7.2, 6.4))
    x, y = players.psl_rpb * 100, players.t20i_rpb * 100
    ax.scatter(x, y, s=np.clip(players.w / 12, 12, 140), color=BLUE, alpha=0.55,
               edgecolor="white", linewidth=0.8, zorder=3)
    lim = (min(x.min(), y.min()) - 5, max(x.max(), y.max()) + 5)
    ax.plot(lim, lim, color=GRAY, linewidth=1, linestyle=(0, (3, 3)), zorder=1)
    ax.plot(lim, [v * res_rate for v in lim], color=INK, linewidth=2, zorder=2)
    ax.text(lim[1] - 1, lim[1] - 2, "Same in both", color=INK_2, fontsize=8.5, ha="right", va="top")
    ax.text(lim[1] - 1, lim[1] * res_rate - 8, f"Typical conversion ({res_rate:.0%})", color=INK,
            fontsize=8.5, ha="right", va="top")
    # label the biggest samples and the biggest movers, sparingly
    pick = pd.concat([players.nlargest(6, "w"), players.nlargest(3, "ratio"), players.nsmallest(3, "ratio")])
    pick = pick.drop_duplicates("player_id").assign(px=lambda d: d.psl_rpb * 100, py=lambda d: d.t20i_rpb * 100)
    label_points(ax, pick, "px", "py", "player_name")
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_xlabel("PSL strike rate")
    ax.set_ylabel("T20I strike rate")
    ax.grid(color=GRID, linewidth=0.8, zorder=0)
    style(ax, "PSL vs T20I strike rate, qualified batters",
          "Each dot is a player; bigger dots = more balls in both competitions")
    return save(fig, fname, "Batters with 200+ balls faced in both.")


converter_chart(bat_res, "The PSL exchange rate for batters",
                "What a player's PSL strike rate converts to in T20Is", "01_exchange_rate_batting.png",
                "strike rate")
converter_chart(bowl_res, "The PSL exchange rate for bowlers",
                "What a bowler's PSL economy converts to in T20Is (below 100% = cheaper in T20Is)",
                "01_exchange_rate_bowling.png", "economy")
scatter_chart(bat_players, bat_res.rate[0], "01_strike_rate_scatter.png")

# ---------------------------------------------------------------- write-up

def table(res):
    lines = ["| Variant | Players | Exchange rate | 95% interval | Whole league |", "|---|---|---|---|---|"]
    for r in res.itertuples():
        ci = "-" if np.isnan(r.lo) else f"{r.lo:.0%} to {r.hi:.0%}"
        lg = "-" if pd.isna(r.league) else f"{r.league:.0%}"
        lines.append(f"| {r.variant} | {r.players} | **{r.rate:.0%}** | {ci} | {lg} |")
    return "\n".join(lines)


b, w = bat_res.iloc[0], bowl_res.iloc[0]
fm_bat = bat_res.iloc[2]
fm_league, all_league = fm_bat.league, b.league
phases = bat_res.iloc[3:]
worst = phases.loc[phases.rate.idxmin()]
best = phases.loc[phases.rate.idxmax()]

md = f"""# Insight 1: The PSL exchange rate

*Data to {as_of()}. Generated by `analysis/insight_01_exchange_rate.py`.*

## Headline

**A PSL strike rate converts to about {b.rate:.0%} of itself in T20Is** (95% interval {b.lo:.0%} to {b.hi:.0%},
{b.players} batters). A batter striking at 150 in the PSL would typically strike at about **{150 * b.rate:.0f}** for
their country. The biggest drop is in the **{worst.variant.lower()}** ({worst.rate:.0%}); the smallest is in the
**{best.variant.lower()}** ({best.rate:.0%}).

For bowlers, **T20I economy is about {w.rate:.0%} of PSL economy** ({w.lo:.0%} to {w.hi:.0%}, {w.players} bowlers):
a bowler going at 8.00 an over in the PSL would typically go at about **{8 * w.rate:.2f}** in T20Is.

## What it means
- **T20Is are a lower-scoring game than the PSL**, and both sides of the ball show it: batters
  score about {1 - b.rate:.0%} slower and bowlers concede about {1 - w.rate:.0%} less. So "PSL runs" are a
  slightly cheaper currency than "T20I runs".
- **The drop is small, and it is the same size as the gap between the leagues.** Against full
  members, all T20I batting is {fm_league:.0%} of PSL batting, and our qualified batters keep
  {fm_bat.rate:.0%}. PSL batting form holds its value at international level about as well as the
  difference between the two competitions would predict.
- **Against all teams, the league-wide figure is much lower ({all_league:.0%})** because associate-nation
  matches are lower scoring. Qualified players mostly play for strong sides, so their own rate
  ({b.rate:.0%}) stays close to the full-members figure.
- This is about **levels** (how much numbers shrink), not about whether the **best** PSL players stay
  the best. That is Insight 2.

![Batting exchange rate](01_exchange_rate_batting.png)

## Batting: strike rate

{table(bat_res)}

![PSL vs T20I strike rate](01_strike_rate_scatter.png)

## Bowling: economy

{table(bowl_res)}

![Bowling exchange rate](01_exchange_rate_bowling.png)

## Sensitivity to the minimum sample

| Minimum balls | Batters | Batting rate | Bowlers | Bowling rate |
|---|---|---|---|---|
""" + "\n".join(
    f"| {bs.variant} | {bs.players} | {bs.rate:.0%} ({bs.lo:.0%} to {bs.hi:.0%}) | {ws.players} | "
    f"{ws.rate:.0%} ({ws.lo:.0%} to {ws.hi:.0%}) |"
    for bs, ws in zip(bat_sens.itertuples(), bowl_sens.itertuples())) + f"""

## How to read this
- **Exchange rate** = how a player's T20I number compares with their own PSL number, averaged across
  players (a weighted geometric mean, weighted by how many balls they have in both).
- **Whole league** = all T20I balls compared with all PSL balls since {PSL_START}. When the players' rate is
  close to the league's, the players are simply moving to a lower-scoring competition; a gap means
  something about these particular players.
- **Same calendar years only** keeps PSL and T20I balls from years in which the player played both, so
  a 2017 PSL season isn't compared with a 2025 T20I season.

## Caveats
- **Selection bias:** only players good enough to be picked have T20I numbers, and good PSL seasons
  are a reason to be picked. Players who did badly in their first few T20Is may have been dropped
  quickly, so they have few balls and little weight here.
- **T20Is include associate nations**, which is why the full-members-only line matters.
- **Afghanistan matches are missing** (withheld by Cricsheet), so T20Is against one of the strongest
  sides aren't counted.
- Roles differ: a player may be asked to anchor for their country and to attack in the PSL.
"""
(OUT / "01_exchange_rate.md").write_text(md, encoding="utf-8")
bat_res.assign(side="batting").pipe(lambda d: pd.concat([d, bowl_res.assign(side="bowling")])) \
    .to_csv(OUT / "data" / "01_exchange_rate.csv", index=False)
bat_players.to_csv(OUT / "data" / "01_batters.csv", index=False)
bowl_players.to_csv(OUT / "data" / "01_bowlers.csv", index=False)

print(bat_res.round(3).to_string(index=False))
print(bowl_res.round(3).to_string(index=False))
print(bat_sens.round(3).to_string(index=False))
print(bowl_sens.round(3).to_string(index=False))
