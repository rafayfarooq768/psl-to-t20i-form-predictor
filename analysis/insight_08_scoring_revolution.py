"""Insight 8: the scoring revolution (era effect).

How much has T20 scoring changed, and does it change who looks good?

Method
- Run rate (runs per over), sixes per 100 balls and dot-ball % by calendar year, for the PSL and
  for T20Is between two full members (associate games would muddy the trend: far more of them are
  played in recent years). Rain-reduced matches are left out.
- PSL run rate by phase (powerplay, middle, death).
- Who moves when era-adjusted: PSL batters with 500+ balls ranked by raw strike rate and by
  era- and phase-adjusted RAA/100. Players whose balls came mostly in low-scoring years rise; players
  from the high-scoring years fall.

Usage: python analysis/insight_08_scoring_revolution.py
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from toolkit import (BLUE, GRAY, GRID, INK, INK_2, ORANGE, OUT, as_of, query, save, style)

AQUA = "#1baf7a"
MIN_BALLS = 500

yearly = query("""
select case when competition = 'psl' then 'PSL'
            when bowling_team_is_full_member and batting_team_is_full_member then 'T20I (full members)'
       end as league,
       match_year as year, phase,
       sum(runs_total) as runs, sum(is_legal_ball::int) as legal,
       sum(is_ball_faced::int) as faced, sum(is_six::int) as sixes, sum(is_four::int) as fours,
       sum(is_dot_faced::int) as dots, count(distinct match_id) as matches
from intermediate.int_deliveries_enriched
where not is_reduced
group by all
having league is not null
""")


def rates(d):
    g = d.groupby(["league", "year"])[["runs", "legal", "faced", "sixes", "fours", "dots", "matches"]].sum().reset_index()
    g["run_rate"] = 6 * g.runs / g.legal
    g["sixes_100"] = 100 * g.sixes / g.faced
    g["fours_100"] = 100 * g.fours / g.faced
    g["dot_pct"] = 100 * g.dots / g.faced
    return g


yr = rates(yearly)
yr = yr[yr.legal >= 6 * 20 * 10]       # at least ~10 full innings in a year
ph = yearly[yearly.league == "PSL"].groupby(["year", "phase"])[["runs", "legal"]].sum().reset_index()
ph["run_rate"] = 6 * ph.runs / ph.legal

# ---------------------------------------------------------------- movers (PSL batters)

movers = query(f"""
with eras as (
    select batter_id as player_id, sum(match_year * is_ball_faced::int) / sum(is_ball_faced::int) as mean_year
    from intermediate.int_deliveries_enriched where competition = 'psl' group by 1
)
select p.player_name, s.balls_faced, s.sr, i.raa_per_100, e.mean_year
from marts.fct_player_comp_stats s
join marts.dim_player p using (player_id)
join marts.mart_player_impact i
  on i.player_id = s.player_id and i.competition = 'psl' and i.opposition = 'all' and i.phase = 'all'
join eras e on e.player_id = s.player_id
where s.competition = 'psl' and s.opposition = 'all' and s.balls_faced >= {MIN_BALLS}
""")
movers["rank_sr"] = movers.sr.rank(ascending=False, method="min").astype(int)
movers["rank_raa"] = movers.raa_per_100.rank(ascending=False, method="min").astype(int)
movers["move"] = movers.rank_sr - movers.rank_raa          # + = rises when era-adjusted

# ---------------------------------------------------------------- charts

LEAGUE_COLOURS = {"PSL": BLUE, "T20I (full members)": ORANGE}


def trend_chart():
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    for league, colour in LEAGUE_COLOURS.items():
        d = yr[yr.league == league].sort_values("year")
        ax.plot(d.year, d.run_rate, color=colour, linewidth=2, marker="o", markersize=5,
                markeredgecolor="white", zorder=3)
        last = d.iloc[-1]
        ax.text(last.year + 0.3, last.run_rate, league, color=INK, fontsize=9, va="center")
    ax.set_xlabel("Year")
    ax.set_ylabel("Runs per over")
    ax.grid(color=GRID, linewidth=0.8, zorder=0)
    ax.set_xlim(yr.year.min() - 0.5, yr.year.max() + 2.8)
    style(ax, "The scoring revolution", "Runs per over by year, matches not shortened by rain")
    return save(fig, "08_run_rate_by_year.png", "T20I line = matches between two ICC full members.")


def phase_chart():
    fig, ax = plt.subplots(figsize=(8.6, 4.8))
    for phase, colour in [("powerplay", BLUE), ("middle", ORANGE), ("death", AQUA)]:
        d = ph[ph.phase == phase].sort_values("year")
        ax.plot(d.year, d.run_rate, color=colour, linewidth=2, marker="o", markersize=5,
                markeredgecolor="white", zorder=3)
        last = d.iloc[-1]
        ax.text(last.year + 0.3, last.run_rate, phase.capitalize(), color=INK, fontsize=9, va="center")
    ax.set_xlabel("Year")
    ax.set_ylabel("Runs per over")
    ax.grid(color=GRID, linewidth=0.8, zorder=0)
    ax.set_xlim(ph.year.min() - 0.5, ph.year.max() + 1.6)
    style(ax, "Where the PSL's extra runs come from", "PSL runs per over by phase and year")
    return save(fig, "08_psl_phase_by_year.png", "Matches not shortened by rain.")


trend_chart()
phase_chart()

# ---------------------------------------------------------------- write-up

def row_for(league, year):
    r = yr[(yr.league == league) & (yr.year == year)]
    return None if r.empty else r.iloc[0]


psl = yr[yr.league == "PSL"].sort_values("year")
t20 = yr[yr.league == "T20I (full members)"].sort_values("year")
p0, p1 = psl.iloc[0], psl.iloc[-1]
t_first = t20.iloc[0]
t_2016 = row_for("T20I (full members)", 2016)
t1 = t20.iloc[-1]
ph0 = ph[ph.year == ph.year.min()].set_index("phase").run_rate
ph1 = ph[ph.year == ph.year.max()].set_index("phase").run_rate
biggest_phase = (ph1 - ph0).drop("reduced", errors="ignore").idxmax()


def year_table():
    lines = ["| Year | PSL runs/over | PSL sixes /100 balls | PSL dot % | T20I (FM) runs/over | T20I (FM) sixes /100 balls |",
             "|---|---|---|---|---|---|"]
    years = sorted(set(yr.year))
    for y in years:
        p, t = row_for("PSL", y), row_for("T20I (full members)", y)
        if p is None and (y < 2016):
            continue
        f = lambda r, c, fmt: "-" if r is None else format(r[c], fmt)
        lines.append(f"| {y} | {f(p, 'run_rate', '.2f')} | {f(p, 'sixes_100', '.1f')} | {f(p, 'dot_pct', '.1f')} | "
                     f"{f(t, 'run_rate', '.2f')} | {f(t, 'sixes_100', '.1f')} |")
    return "\n".join(lines)


def mover_table(d):
    lines = ["| Player | PSL balls | Strike rate (rank) | RAA/100, era-adjusted (rank) | Places moved | Typical year |",
             "|---|---|---|---|---|---|"]
    for r in d.itertuples():
        lines.append(f"| {r.player_name} | {r.balls_faced:,} | {r.sr:.1f} ({r.rank_sr}) | {r.raa_per_100:+.1f} ({r.rank_raa}) | "
                     f"{r.move:+d} | {r.mean_year:.0f} |")
    return "\n".join(lines)


risers = movers.sort_values("move", ascending=False).head(8)
fallers = movers.sort_values("move").head(8)
corr_year_move = np.corrcoef(movers.mean_year, movers.move)[0, 1]

md = f"""# Insight 8: The scoring revolution

*Data to {as_of()}. Generated by `analysis/insight_08_scoring_revolution.py`.*

## Headline

**PSL scoring has gone from {p0.run_rate:.2f} runs an over in {int(p0.year)} to {p1.run_rate:.2f} in {int(p1.year)}** (+{(p1.run_rate / p0.run_rate - 1):.0%}),
and **sixes from {p0.sixes_100:.1f} to {p1.sixes_100:.1f} per 100 balls** ({p1.sixes_100 / p0.sixes_100:.1f}x). T20Is between full members went from
{t_2016.run_rate:.2f} in 2016 to {t1.run_rate:.2f} in {int(t1.year)}. The biggest PSL jump is in the **{biggest_phase}**
(+{ph1[biggest_phase] - ph0[biggest_phase]:.1f} runs an over).

**So a strike rate of 130 meant something very different in {int(p0.year)} and {int(p1.year)}.** Ranked by raw strike rate, recent
players look best. Ranked by era-adjusted impact (each ball compared with the average for its year
and phase), players from the low-scoring early seasons move up and some recent players move down.
Across {len(movers)} PSL batters with {MIN_BALLS}+ balls, the correlation between a player's typical year and how far he
moves is **{corr_year_move:.2f}**: the earlier he played, the more era adjustment helps him.

![Run rate by year](08_run_rate_by_year.png)

## By year

{year_table()}

![PSL phases](08_psl_phase_by_year.png)

## Who moves when era-adjusted (PSL batters, {MIN_BALLS}+ balls)

### Rise the most

{mover_table(risers)}

### Fall the most

{mover_table(fallers)}

The adjustment is for **phase as well as year**. Several of the fallers are finishers, who face most of
their balls in the death overs, where an average batter scores fastest. So part of their drop is
the phase adjustment (a 140 strike rate at the death is ordinary), not only the era. The risers are
mostly top-order players from the early, low-scoring seasons.

## Why it matters for this project
- Every comparison in Insights 1, 2, 3, 6 and 10 that uses RAA/100 or runs saved is already adjusted
  for year and phase, so a 2017 PSL season isn't compared with a 2025 T20I season.
- Raw strike rates in the dashboard should always be shown with the era next to them.

## Caveats
- **T20I trend uses full-member matches only**; all T20Is (including associates) are lower scoring and
  far more numerous in recent years, which would hide the trend.
- The PSL changed venues (UAE to Pakistan) over the same years, which also affects scoring.
  Insight 9 separates venue from era.
- The latest year is partial (data to {as_of()}).
"""
(OUT / "08_scoring_revolution.md").write_text(md, encoding="utf-8")
yr.to_csv(OUT / "data" / "08_run_rate_by_year.csv", index=False)
ph.to_csv(OUT / "data" / "08_psl_phase_by_year.csv", index=False)
movers.to_csv(OUT / "data" / "08_era_movers.csv", index=False)

print(yr[["league", "year", "matches", "run_rate", "sixes_100", "dot_pct"]].round(2).to_string(index=False))
print(ph.pivot(index="year", columns="phase", values="run_rate").round(2))
print("corr", round(corr_year_move, 2))
print(risers.round(1).to_string(index=False))
print(fallers.round(1).to_string(index=False))
