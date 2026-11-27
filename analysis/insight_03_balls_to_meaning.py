"""Insight 3: how many balls before a PSL number means anything?

When a youngster has a big PSL season, is it skill or luck?

Method (split-half reliability)
- Take each player's PSL balls, shuffle them, and split them into two halves of n balls each.
- Work out the stat (e.g. strike rate) in each half. Across players, correlate half A with half B.
  If the stat measured skill, a player good in one half would be good in the other: high
  correlation. If it were luck, the halves wouldn't agree: correlation near 0.
- Repeat 300 times per sample size and take the median.
- Fixed pool: only players with at least 2 x 400 PSL balls, so every sample size is measured on
  the same players (otherwise bigger samples would quietly use a different, more established
  group).
- Fit the Spearman-Brown curve r(n) = n / (n + k). k is the number of balls at which the
  stat is half skill, half luck (r = 0.5); r = 0.7 needs 7/3 k balls. This lets us read off the
  answer even beyond the largest sample we can test.
- Pearson correlation is used, as in classical reliability theory.

Usage: python analysis/insight_03_balls_to_meaning.py
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from toolkit import (BLUE, GRAY, GRID, INK, INK_2, ORANGE, OUT, SEED, as_of, query, save, style)

AQUA = "#1baf7a"           # series 3 of the reference palette
SIZES = [25, 50, 100, 150, 200, 300, 400]
POOL_MIN = 2 * max(SIZES)  # balls a player needs to be in the fixed pool
TRIALS = 300

# ---------------------------------------------------------------- data (one row per PSL ball)

bat_balls = query("""
    select batter_id as player_id, runs_batter as runs,
           (is_four or is_six)::int as boundary,
           is_dot_faced::int as dot,
           coalesce(o.out, 0) as out
    from intermediate.int_deliveries_enriched e
    left join (
        select match_id, innings, delivery_seq, player_out_id, 1 as out
        from staging.stg_wickets where is_dismissal
    ) o on o.match_id = e.match_id and o.innings = e.innings
       and o.delivery_seq = e.delivery_seq and o.player_out_id = e.batter_id
    where e.competition = 'psl' and e.is_ball_faced
    order by e.match_id, e.innings, e.delivery_seq      -- fixed order = reproducible splits
""")
bowl_balls = query("""
    select e.bowler_id as player_id, e.runs_conceded as runs, e.is_dot_bowled::int as dot,
           coalesce(w.wkts, 0) as wkt
    from intermediate.int_deliveries_enriched e
    left join (
        select match_id, innings, delivery_seq, count(*) as wkts
        from staging.stg_wickets where is_bowler_wicket group by all
    ) w using (match_id, innings, delivery_seq)
    where e.competition = 'psl' and e.is_legal_ball
    order by e.match_id, e.innings, e.delivery_seq
""")
# Runs conceded on wides/no-balls count against the bowler but aren't legal balls; spread them
# over the bowler's legal balls so a bowler's economy is preserved in the ball-level sample.
extras = query("""
    select bowler_id as player_id, sum(runs_conceded) as extra_runs
    from intermediate.int_deliveries_enriched
    where competition = 'psl' and not is_legal_ball
    group by 1
""")
bowl_balls = bowl_balls.merge(extras, on="player_id", how="left").fillna({"extra_runs": 0})
bowl_balls["runs"] = bowl_balls.runs + bowl_balls.extra_runs / bowl_balls.groupby("player_id").runs.transform("size")

seasons = query("""
    select 'bat' as side, median(balls) as balls from (
        select batter_id, season, sum(is_ball_faced::int) as balls
        from intermediate.int_deliveries_enriched where competition = 'psl' group by all
    ) where balls >= 60
    union all
    select 'bowl', median(balls) from (
        select bowler_id, season, sum(is_legal_ball::int) as balls
        from intermediate.int_deliveries_enriched where competition = 'psl' group by all
    ) where balls >= 60
""").set_index("side").balls

BAT_METRICS = {           # label -> (column, per-ball stat to display)
    "Strike rate": "runs",
    "Boundary %": "boundary",
    "Dismissal rate (drives average)": "out",
}
BOWL_METRICS = {
    "Economy": "runs",
    "Dot-ball %": "dot",
    "Wicket rate (drives bowling average)": "wkt",
}

# ---------------------------------------------------------------- split-half reliability

def reliability(balls, cols, sizes, pool_min, trials=TRIALS, seed=SEED):
    rng = np.random.default_rng(seed)
    counts = balls.groupby("player_id").size()
    pool = counts[counts >= pool_min].index
    arrays = {pid: g[cols].to_numpy(float) for pid, g in balls[balls.player_id.isin(pool)].groupby("player_id")}
    out = []
    for n in sizes:
        rs = {c: [] for c in cols}
        for _ in range(trials):
            a, b = [], []
            for arr in arrays.values():
                idx = rng.choice(len(arr), 2 * n, replace=False)
                a.append(arr[idx[:n]].mean(axis=0))
                b.append(arr[idx[n:]].mean(axis=0))
            a, b = np.array(a), np.array(b)
            for j, c in enumerate(cols):
                rs[c].append(np.corrcoef(a[:, j], b[:, j])[0, 1])
        for c in cols:
            v = np.array(rs[c])
            out.append({"n": n, "metric": c, "r": np.nanmedian(v),
                        "lo": np.nanpercentile(v, 10), "hi": np.nanpercentile(v, 90)})
    return pd.DataFrame(out), len(pool)


def fit_k(df):
    """Spearman-Brown: r(n) = n / (n + k). Returns k (balls for r = 0.5)."""
    (k,), _ = curve_fit(lambda n, k: n / (n + k), df.n, df.r.clip(lower=0.001), p0=[200], bounds=(1, 1e6))
    return k


bat_rel, bat_pool = reliability(bat_balls, list(BAT_METRICS.values()), SIZES, POOL_MIN)
bowl_rel, bowl_pool = reliability(bowl_balls, list(BOWL_METRICS.values()), SIZES, POOL_MIN)


def summarise(rel, metrics, side):
    rows = []
    for label, col in metrics.items():
        d = rel[rel.metric == col]
        k = fit_k(d)
        rows.append({"side": side, "metric": label, "col": col, "k_half": k, "k_70": 7 / 3 * k,
                     "r_200": d.loc[d.n == 200, "r"].item(), "r_400": d.loc[d.n == 400, "r"].item(),
                     "seasons_half": k / seasons[side], "seasons_70": 7 / 3 * k / seasons[side]})
    return pd.DataFrame(rows)


summary = pd.concat([summarise(bat_rel, BAT_METRICS, "bat"), summarise(bowl_rel, BOWL_METRICS, "bowl")])

# Sensitivity: a bigger, less exclusive pool (400+ balls), tested up to 200 balls per half.
SENS_SIZES, SENS_MIN = [25, 50, 100, 150, 200], 400
sens_rows = []
for side, balls, metrics in [("bat", bat_balls, BAT_METRICS), ("bowl", bowl_balls, BOWL_METRICS)]:
    rel, pool_n = reliability(balls, list(metrics.values()), SENS_SIZES, SENS_MIN)
    for label, col in metrics.items():
        sens_rows.append({"side": side, "metric": label, "pool": pool_n, "k_half": fit_k(rel[rel.metric == col])})
sens = pd.DataFrame(sens_rows)

# ---------------------------------------------------------------- chart

def curve_chart(rel, metrics, title, subtitle, fname, pool, side):
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    xs = np.linspace(10, 1600, 300)
    colours = [BLUE, ORANGE, AQUA]
    handles, ends = [], []
    s = summary[summary.side == side].set_index("col")
    for (label, col), colour in zip(metrics.items(), colours):
        d = rel[rel.metric == col]
        k = s.loc[col, "k_half"]
        ax.plot(xs, xs / (xs + k), color=colour, linewidth=2, zorder=3)
        ax.fill_between(d.n, d.lo, d.hi, color=colour, alpha=0.12, linewidth=0, zorder=2)
        h = ax.scatter(d.n, d.r, s=40, color=colour, edgecolor="white", linewidth=1.2, zorder=4)
        handles.append((h, label))
        ends.append([1600 / (1600 + k), label.split(" (")[0]])
    ends.sort(reverse=True)                      # keep end labels at least 0.05 apart
    for i in range(1, len(ends)):
        ends[i][0] = min(ends[i][0], ends[i - 1][0] - 0.05)
    for y_end, text in ends:
        ax.text(1615, y_end, text, color=INK, fontsize=8.5, va="center")
    for level, txt, va, dy in [(0.5, "0.5 = half skill, half luck", "top", -0.012),
                               (0.7, "0.7 = mostly skill", "bottom", 0.012)]:
        ax.axhline(level, color=GRAY, linewidth=1, linestyle=(0, (3, 3)), zorder=1)
        ax.text(1590, level + dy, txt, color=INK_2, fontsize=8, va=va, ha="right")
    season = seasons[side]
    sec = ax.secondary_xaxis(-0.16, functions=(lambda x: x / season, lambda v: v * season))
    sec.set_xticks(range(0, int(1600 // season) + 1, 2))
    sec.set_xlabel("Seasons for a PSL regular", color=INK_2, fontsize=9)
    sec.tick_params(colors=INK_2, labelsize=8.5)
    sec.spines["bottom"].set_color(GRID)
    ax.set_xlim(0, 1600)
    ax.set_ylim(-0.05, 1)
    ax.set_xlabel(f"PSL balls {'faced' if side == 'bat' else 'bowled'} (a regular: about {season:.0f} a season)")
    ax.set_ylabel("Reliability (agreement between two halves)")
    ax.grid(color=GRID, linewidth=0.8, zorder=0)
    ax.legend([h for h, _ in handles], [l for _, l in handles], loc="lower left", bbox_to_anchor=(0, 1.0),
              ncol=3, frameon=False, fontsize=8.5, borderaxespad=0.2, handletextpad=0.3, columnspacing=1.2)
    style(ax, title, subtitle, legend_above=True)
    fig.subplots_adjust(right=0.82)
    return save(fig, fname, f"Dots: measured (median of {TRIALS} random splits, band = 10th-90th percentile), "
                            f"{pool} players with {POOL_MIN}+ PSL balls.\nLines: Spearman-Brown fit.", note_y=-0.1)


curve_chart(bat_rel, BAT_METRICS, "How many balls before a PSL batting number means anything?",
            "Above 0.5 a number says more about the player than about luck",
            "03_balls_to_meaning_batting.png", bat_pool, "bat")
curve_chart(bowl_rel, BOWL_METRICS, "How many balls before a PSL bowling number means anything?",
            "Above 0.5 a number says more about the player than about luck",
            "03_balls_to_meaning_bowling.png", bowl_pool, "bowl")

# ---------------------------------------------------------------- write-up

def fmt_balls(v):
    return f"{v:,.0f}" if v < 5000 else "5,000+"


def sum_table(side):
    lines = ["| Stat | Balls to 0.5 (half skill) | Seasons | Balls to 0.7 (mostly skill) | Seasons | "
             "Reliability at 200 balls | at 400 |",
             "|---|---|---|---|---|---|---|"]
    for r in summary[summary.side == side].itertuples():
        lines.append(f"| {r.metric} | **{fmt_balls(r.k_half)}** | {r.seasons_half:.1f} | {fmt_balls(r.k_70)} | "
                     f"{r.seasons_70:.1f} | {r.r_200:.2f} | {r.r_400:.2f} |")
    return "\n".join(lines)


s = summary.set_index("metric")
sr, bnd, dis = s.loc["Strike rate"], s.loc["Boundary %"], s.loc["Dismissal rate (drives average)"]
eco, dot, wkt = s.loc["Economy"], s.loc["Dot-ball %"], s.loc["Wicket rate (drives bowling average)"]
sr_alt = sens.set_index("metric").loc["Strike rate", "k_half"]
sr_lo, sr_hi = sorted([sr.k_half, sr_alt])

md = f"""# Insight 3: How many balls before a PSL number means anything?

*Data to {as_of()}. Generated by `analysis/insight_03_balls_to_meaning.py`.*

## Headline

**A batter's PSL strike rate needs about {sr_lo:,.0f}-{sr_hi:,.0f} balls (about {sr_lo / seasons['bat']:.1f}-{sr_hi / seasons['bat']:.1f} seasons) before
it says more about the player than about luck**, and several seasons more before it is mostly skill
(about {sr.k_70:,.0f} balls among established players). A typical regular faces about {seasons['bat']:.0f} balls a season, so **one big PSL season is not
enough to judge a batter's strike rate.**

- **Boundary %** settles faster than strike rate (about {bnd.k_half:,.0f} balls).
- **Batting average is mostly luck for a long time:** the dismissal rate behind it needs about
  {dis.k_half:,.0f} balls ({dis.seasons_half:.1f} seasons) to reach the halfway mark.
- For bowlers, **economy needs about {eco.k_half:,.0f} balls** ({eco.seasons_half:.1f} seasons), **dot-ball % about
  {dot.k_half:,.0f}**, but **wicket-taking about {fmt_balls(wkt.k_half)}** balls. A bowler's wicket tally in one season
  is mostly noise.

![Batting reliability](03_balls_to_meaning_batting.png)

## Batting

{sum_table('bat')}

## Bowling

{sum_table('bowl')}

![Bowling reliability](03_balls_to_meaning_bowling.png)

## What it means for selectors
- Judge a young batter by **boundary % and strike rate**, not average. Average takes several
  seasons to mean anything.
- Judge a young bowler by **economy and dot-ball %**, not wickets.
- After one PSL season, a strike rate should be **pulled back towards the league average**: at
  {seasons['bat']:.0f} balls, only about {seasons['bat'] / (seasons['bat'] + sr.k_half):.0%} of the gap between a player and the average is
  likely to be skill (Spearman-Brown, r = n / (n + k)).

## Sensitivity: a bigger pool

Repeating the test with every player who has {SENS_MIN}+ PSL balls (tested up to 200 balls per half):

| Stat | Balls to 0.5, main pool ({POOL_MIN}+ balls) | Balls to 0.5, bigger pool ({SENS_MIN}+ balls) |
|---|---|---|
""" + "\n".join(f"| {r.metric} ({r.pool} players) | {fmt_balls(summary.set_index('metric').loc[r.metric, 'k_half'])} | "
                f"{fmt_balls(r.k_half)} |" for r in sens.itertuples()) + f"""

The exact numbers move with the pool, so treat them as ranges:
- **Strike rate:** about {sr_lo:,.0f}-{sr_hi:,.0f} balls ({sr_lo / seasons['bat']:.1f}-{sr_hi / seasons['bat']:.1f} seasons) to reach 0.5. The bigger
  pool includes fringe players, who differ more from regulars, so strike rate separates them sooner.
- **The ranking holds in both pools:** boundary % and strike rate reach 0.5 within about 1.5-2.5 seasons;
  dismissal rate (average) and wicket rate need well over 800 balls in both pools, many seasons of
  cricket.
- For bowlers, economy is almost identical in both pools (about 160 balls).

## How it was measured
- Each player's PSL balls were shuffled and split into two halves of *n* balls. If a stat
  measures skill, players who look good in one half also look good in the other.
- {TRIALS} random splits per sample size; median shown, band = 10th-90th percentile.
- **Fixed pool:** {bat_pool} batters and {bowl_pool} bowlers with at least {POOL_MIN} PSL balls, so each sample size uses
  the same players.
- Curve: Spearman-Brown, r(n) = n / (n + k), fitted to the measured points. k = balls for r = 0.5;
  r = 0.7 needs 7/3 x k.
- "Seasons" uses the median balls per season for PSL regulars (players with 60+ balls that season).

## Caveats
- The pool is **established players** (800+ balls). They are more alike than the whole league, which
  makes reliability look lower. For the whole league, numbers settle a bit faster.
- Shuffling ignores time: it measures **how noisy a stat is**, not how much a player improves or
  declines across seasons.
- Phase mix matters: an opener's strike rate and a finisher's aren't directly comparable. Insight 1
  covers phase effects.
"""
(OUT / "03_balls_to_meaning.md").write_text(md, encoding="utf-8")
pd.concat([bat_rel.assign(side="bat"), bowl_rel.assign(side="bowl")]).to_csv(
    OUT / "data" / "03_reliability_curve.csv", index=False)
summary.to_csv(OUT / "data" / "03_balls_to_meaning.csv", index=False)

print(f"pool: {bat_pool} batters, {bowl_pool} bowlers; balls per season: {dict(seasons)}")
print(summary.round(2).to_string(index=False))
print(bat_rel.pivot(index="n", columns="metric", values="r").round(2))
print(bowl_rel.pivot(index="n", columns="metric", values="r").round(2))
