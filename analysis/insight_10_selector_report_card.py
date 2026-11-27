"""Insight 10: the selector's report card.

Do Pakistan's selectors pick the players the PSL data recommends?

Method
- Pool: Pakistani PSL players (dim_player.is_pakistani: anyone who has played a T20I for Pakistan,
  even if he later switched country, plus uncapped players labelled Pakistani in
  seeds/player_nationality.csv) with >= MIN_BALLS PSL balls.
- PSL impact: era- and phase-adjusted (RAA/100 for batters, runs saved per 24 balls for bowlers).
- Luck-adjusted ("shrunk") impact, using Insight 3: impact x n / (n + k). k = balls at which a stat
  is half skill, half luck (k = 300 for batting tempo, 160 for economy). A great 150-ball season is
  pulled most of the way back to average; a great 1,500-ball career keeps most of its value.
- Caps: T20Is for Pakistan since the PSL began (4 Feb 2016), from our data (Afghanistan matches are
  withheld by Cricsheet, so a few caps are missing).
- Lists: top PSL performers with few caps, and much-capped players with below-average PSL impact.
- Link: rank correlation between luck-adjusted PSL impact and caps.

This uses one input only. Selection also depends on fitness, role, team balance, domestic and
international form, and the conditions a squad is picked for.

Usage: python analysis/insight_10_selector_report_card.py
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from toolkit import (BLUE, GRAY, GRID, INK, INK_2, ORANGE, OUT, as_of, corr_ci, label_points, query,
                     save, style)

MIN_BALLS = 250
K_BAT, K_BOWL = 300, 160          # from Insight 3 (strike rate 195-314; economy ~160)
PSL_START = "2016-02-04"
FEW_CAPS = 5
MANY_CAPS = 20

players = query(f"""
with caps as (
    select mp.player_id,
           count(distinct m.match_id) filter (where m.match_dt >= date '{PSL_START}') as caps_since_psl,
           count(distinct m.match_id)                                            as caps_total
    from raw.match_players mp
    join staging.stg_matches m using (match_id)
    where m.competition = 't20i' and mp.team_raw = 'Pakistan' and m.n_innings > 0
    group by 1
),
pos as (
    select player_id, median(batting_position) as psl_bat_pos
    from intermediate.int_batting_innings where competition = 'psl' group by 1
),
seasons as (
    select player_id, count(distinct season) as psl_seasons, max(match_year) as last_psl_year
    from (select batter_id as player_id, season, match_year from intermediate.int_deliveries_enriched
          where competition = 'psl'
          union all
          select bowler_id, season, match_year from intermediate.int_deliveries_enriched
          where competition = 'psl')
    group by 1
)
select p.player_id, p.player_name, p.nationality_source,
       i.balls_faced, i.raa_per_100, i.balls_bowled, i.runs_saved_per_24,
       coalesce(c.caps_since_psl, 0) as caps, coalesce(c.caps_total, 0) as caps_total,
       pos.psl_bat_pos, s.psl_seasons, s.last_psl_year,
       f.batting_avg as psl_avg, f.sr as psl_sr, f.economy as psl_econ
from marts.dim_player p
left join marts.fct_player_comp_stats f
  on f.player_id = p.player_id and f.competition = 'psl' and f.opposition = 'all'
join marts.mart_player_impact i
  on i.player_id = p.player_id and i.competition = 'psl' and i.opposition = 'all' and i.phase = 'all'
left join caps c on c.player_id = p.player_id
left join pos on pos.player_id = p.player_id
left join seasons s on s.player_id = p.player_id
where p.is_pakistani
""")
unlabelled = query("""
    select count(*) as n from marts.dim_player p
    join marts.fct_player_comp_stats s on s.player_id = p.player_id and s.competition = 'psl' and s.opposition = 'all'
    where p.nationality is null and (coalesce(s.balls_faced, 0) >= 250 or coalesce(s.balls_bowled, 0) >= 250)
""").n[0]


def prep(side):
    if side == "bat":
        # specialist batters only: usually bat in the top 7 (bowlers' batting is not why they are picked)
        d = players[(players.balls_faced >= MIN_BALLS) & (players.psl_bat_pos <= 7)].copy()
        d["balls"], d["impact"], k = d.balls_faced, d.raa_per_100, K_BAT
    else:
        d = players[players.balls_bowled >= MIN_BALLS].copy()
        d["balls"], d["impact"], k = d.balls_bowled, d.runs_saved_per_24, K_BOWL
    d["reliability"] = d.balls / (d.balls + k)
    d["adj_impact"] = d.impact * d.reliability
    d["rank"] = d.adj_impact.rank(ascending=False).astype(int)
    return d.sort_values("adj_impact", ascending=False).reset_index(drop=True)


bat, bowl = prep("bat"), prep("bowl")
links = {side: corr_ci(d.adj_impact, d.caps) for side, d in [("bat", bat), ("bowl", bowl)]}

# ---------------------------------------------------------------- chart

def chart(d, side, fname):
    unit = "scoring tempo: runs above average per 100 balls" if side == "bat" else "runs saved per 24 balls"
    fig, ax = plt.subplots(figsize=(8.6, 6.2))
    overlooked = (d.caps <= FEW_CAPS) & (d["rank"] <= 15)
    overpicked = (d.caps >= MANY_CAPS) & (d.adj_impact < 0)
    other = ~(overlooked | overpicked)
    s = np.clip(d.balls / 10, 15, 160)
    ax.axvline(0, color=INK_2, linewidth=1, zorder=1)
    ax.scatter(d.adj_impact[other], d.caps[other], s=s[other], color=BLUE, alpha=0.45,
               edgecolor="white", linewidth=0.8, zorder=2, label="Other players")
    ax.scatter(d.adj_impact[overlooked], d.caps[overlooked], s=s[overlooked], color=ORANGE,
               edgecolor="white", linewidth=0.8, zorder=3,
               label=f"Top-15 PSL impact, {FEW_CAPS} or fewer caps")
    ax.scatter(d.adj_impact[overpicked], d.caps[overpicked], s=s[overpicked], color=GRAY,
               edgecolor="white", linewidth=0.8, zorder=3,
               label=f"{MANY_CAPS}+ caps, below-average PSL impact")
    lab = pd.concat([d[overlooked], d.head(3), d.nlargest(4, "caps"), d[overpicked]]).drop_duplicates("player_id")
    label_points(ax, lab, "adj_impact", "caps", "player_name")
    ax.set_xlabel(f"PSL impact, luck-adjusted ({unit}; 0 = league average)")
    ax.set_ylabel("T20I caps for Pakistan since Feb 2016")
    ax.grid(color=GRID, linewidth=0.8, zorder=0)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, frameon=False, fontsize=8,
              borderaxespad=0.2, handletextpad=0.2, columnspacing=1.0)
    for h in ax.get_legend().legend_handles:
        h.set_sizes([40])
    who = "batters" if side == "bat" else "bowlers"
    style(ax, f"Selector's report card: {who}",
          f"Pakistani PSL {who} with {MIN_BALLS}+ PSL balls. Right = better in the PSL; up = more T20I caps",
          legend_above=True)
    return save(fig, fname, "Dot size = PSL balls. Afghanistan T20Is withheld by Cricsheet, so a few caps are missing.")


chart(bat, "bat", "10_report_card_batting.png")
chart(bowl, "bowl", "10_report_card_bowling.png")

# ---------------------------------------------------------------- write-up

def fmt_pos(v):
    return "-" if pd.isna(v) else f"{v:.0f}"


def overlooked_table(d, side):
    unit = "RAA/100" if side == "bat" else "Saved/24"
    rows = d[(d.caps <= FEW_CAPS) & (d["rank"] <= 15)]
    lines = [f"| PSL rank | Player | PSL balls | Raw {unit} | Luck-adjusted | "
             f"{'PSL avg / SR | Usual position | ' if side == 'bat' else 'PSL economy | '}Caps since 2016 | Last PSL |",
             "|---|---|---|---|---|---|" + ("---|" if side == "bat" else "") + "---|---|"]
    for r in rows.itertuples():
        extra = (f"{r.psl_avg:.1f} / {r.psl_sr:.0f} | {fmt_pos(r.psl_bat_pos)} | " if side == "bat"
                 else f"{r.psl_econ:.2f} | ")
        lines.append(f"| {r.rank} | {r.player_name} | {r.balls:,.0f} | {r.impact:+.1f} | **{r.adj_impact:+.1f}** | "
                     f"{extra}{r.caps} | {r.last_psl_year} |")
    return "\n".join(lines)


def overpicked_table(d, side):
    unit = "RAA/100" if side == "bat" else "Saved/24"
    rows = d[(d.caps >= MANY_CAPS) & (d.adj_impact < 0)].sort_values("caps", ascending=False)
    if rows.empty:
        return "_None: every player with 20+ caps since 2016 is above average in the PSL._"
    lines = [f"| Player | Caps since 2016 | PSL balls | Raw {unit} | Luck-adjusted | "
             f"{'PSL avg / SR | ' if side == 'bat' else 'PSL economy | '}PSL rank (of {len(d)}) |",
             "|---|---|---|---|---|---|---|"]
    for r in rows.itertuples():
        extra = f"{r.psl_avg:.1f} / {r.psl_sr:.0f}" if side == "bat" else f"{r.psl_econ:.2f}"
        lines.append(f"| {r.player_name} | {r.caps} | {r.balls:,.0f} | {r.impact:+.1f} | **{r.adj_impact:+.1f}** | "
                     f"{extra} | {r.rank} |")
    return "\n".join(lines)


def top_table(d, side, n=10):
    unit = "RAA/100" if side == "bat" else "Saved/24"
    lines = [f"| Rank | Player | PSL balls | Raw {unit} | Luck-adjusted | "
             f"{'PSL avg / SR' if side == 'bat' else 'PSL economy'} | Caps since 2016 |", "|---|---|---|---|---|---|---|"]
    for r in d.head(n).itertuples():
        extra = f"{r.psl_avg:.1f} / {r.psl_sr:.0f}" if side == "bat" else f"{r.psl_econ:.2f}"
        lines.append(f"| {r.rank} | {r.player_name} | {r.balls:,.0f} | {r.impact:+.1f} | **{r.adj_impact:+.1f}** | "
                     f"{extra} | {r.caps} |")
    return "\n".join(lines)


lb, lw = links["bat"]["spearman"], links["bowl"]["spearman"]
n_over_bat = int(((bat.caps <= FEW_CAPS) & (bat["rank"] <= 15)).sum())
n_over_bowl = int(((bowl.caps <= FEW_CAPS) & (bowl["rank"] <= 15)).sum())

md = f"""# Insight 10: The selector's report card

*Data to {as_of()}. Generated by `analysis/insight_10_selector_report_card.py`.*

> **Read this first.** This compares selection with **one** input: PSL numbers. Selectors also weigh
> fitness, role and team balance, domestic and international form, conditions, and things no
> scorecard shows. A name on these lists is a question worth asking, not proof of a mistake.

## Headline

**Bowlers' caps follow their PSL impact; batters' caps don't follow PSL scoring tempo at all.**
Across {len(bowl)} Pakistani bowlers, the link between luck-adjusted PSL impact (runs saved) and T20I caps
since 2016 is **{lw[0]:.2f}** (95% interval {lw[1]:.2f} to {lw[2]:.2f}). Across {len(bat)} Pakistani top-7 batters, the link
between luck-adjusted PSL **scoring tempo** and caps is **{lb[0]:.2f}** ({lb[1]:.2f} to {lb[2]:.2f}): no link.
(1 = caps follow PSL impact exactly; 0 = no link.)

That doesn't mean batters are picked at random. The batting measure here is **tempo** (runs per
ball compared with an average batter), and it doesn't reward **staying in**. Batters with big PSL
averages but average tempo, the classic anchors, score below zero on it and have many caps. Whether
Pakistan should value tempo more is exactly the debate this measure informs; see Insight 5.

**{n_over_bat} of the top 15 PSL batters and {n_over_bowl} of the top 15 PSL bowlers have {FEW_CAPS} or fewer T20I caps** since
the PSL began.

![Batting report card](10_report_card_batting.png)

## Batters

### Top PSL performers with {FEW_CAPS} or fewer caps

{overlooked_table(bat, 'bat')}

### {MANY_CAPS}+ caps with below-average PSL impact

{overpicked_table(bat, 'bat')}

### The PSL's top 10 Pakistani batters, for reference

{top_table(bat, 'bat')}

## Bowlers

![Bowling report card](10_report_card_bowling.png)

### Top PSL performers with {FEW_CAPS} or fewer caps

{overlooked_table(bowl, 'bowl')}

### {MANY_CAPS}+ caps with below-average PSL impact

{overpicked_table(bowl, 'bowl')}

### The PSL's top 10 Pakistani bowlers, for reference

{top_table(bowl, 'bowl')}

## How it was measured
- **Pool:** Pakistani players with {MIN_BALLS}+ PSL balls faced (batters) or bowled (bowlers). Capped players are
  identified by their T20I team; uncapped players by a hand-checked list
  (`dbt_cricket/seeds/player_nationality.csv`).
- **PSL impact (raw):** era- and phase-adjusted. Batters: runs above an average PSL batter per 100
  balls, on the same kind of balls (same season and phase). Bowlers: runs saved per 24 balls (4
  overs) compared with an average PSL bowler.
- **Luck-adjusted:** raw impact x balls / (balls + k), with k = {K_BAT} for batters and {K_BOWL} for bowlers, the
  points at which strike rate and economy are half skill, half luck (Insight 3). A player with
  {K_BAT} PSL balls keeps half of his edge; one with 1,200 keeps 80%.
- **Caps:** T20Is for Pakistan since {PSL_START}, the start of the first PSL.

## Caveats
- **Selection uses much more than PSL numbers** (see the note at the top).
- **Batting impact is tempo only.** It doesn't count the value of not getting out, so anchors with
  high averages look worse on it than they are overall. PSL average and strike rate are shown next to
  it for that reason. Bowlers' batting is excluded (top-7 batters only).
- **Timing:** caps are counted since 2016, whatever the player's age. A young player may simply not
  have been picked *yet*, and an older one may have been capped before the PSL existed.
- **Role:** a top-order PSL batter and a finisher are both compared with the average batter in the
  same phases, but international squads pick for specific roles.
- **Afghanistan T20Is are withheld by Cricsheet**, so caps from those matches are missing (a handful per
  player at most).
- **{unlabelled} PSL players with {MIN_BALLS}+ balls have no nationality yet** (uncapped and not in the hand-checked list).
"""
(OUT / "10_selector_report_card.md").write_text(md, encoding="utf-8")
pd.concat([bat.assign(side="bat"), bowl.assign(side="bowl")]).to_csv(OUT / "data" / "10_report_card.csv", index=False)

cols = ["rank", "player_name", "balls", "impact", "adj_impact", "caps", "psl_bat_pos", "last_psl_year"]
print(f"bat n={len(bat)} link={lb}; bowl n={len(bowl)} link={lw}; unlabelled={unlabelled}")
print(bat[cols].head(20).round(1).to_string(index=False))
print(bat[(bat.caps >= MANY_CAPS) & (bat.adj_impact < 0)][cols].round(1).to_string(index=False))
print(bowl[cols].head(20).round(1).to_string(index=False))
print(bowl[(bowl.caps >= MANY_CAPS) & (bowl.adj_impact < 0)][cols].round(1).to_string(index=False))
