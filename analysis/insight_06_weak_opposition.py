"""Insight 6: the weak-opposition inflation index.

How much of a player's T20I record comes from matches against associate nations?

Method
- Pool: PSL players with >= 200 T20I balls (faced or bowled) and >= 100 against full members.
- Era- and phase-adjusted impact (RAA/100 for batters, runs saved per 24 balls for bowlers),
  against all teams and against full members only (from mart_player_impact).
- Inflation index = impact against all teams - impact against full members only: how many runs
  (per 100 balls, or per 4 overs) the record gains from associate games.
- Associate share = share of a player's T20I balls that came against associate nations.
- Impact against associates alone is recovered from the two: (all x n_all - fm x n_fm) / (n_all - n_fm).

Usage: python analysis/insight_06_weak_opposition.py
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from toolkit import (BLUE, GRAY, GRID, INK, INK_2, ORANGE, OUT, as_of, label_points, query, save, style)

MIN_ALL, MIN_FM = 200, 100

df = query("""
select p.player_id, p.player_name, p.nationality, p.is_pakistani, p.t20i_teams_alpha,
       a.balls_faced as bat_all_balls, a.raa_per_100 as bat_all, f.balls_faced as bat_fm_balls, f.raa_per_100 as bat_fm,
       a.balls_bowled as bowl_all_balls, a.runs_saved_per_24 as bowl_all,
       f.balls_bowled as bowl_fm_balls, f.runs_saved_per_24 as bowl_fm
from marts.dim_player p
join marts.mart_player_impact a
  on a.player_id = p.player_id and a.competition = 't20i' and a.opposition = 'all' and a.phase = 'all'
left join marts.mart_player_impact f
  on f.player_id = p.player_id and f.competition = 't20i' and f.opposition = 'full_members' and f.phase = 'all'
where p.psl_matches > 0
""")


def prep(side):
    d = df[(df[f"{side}_all_balls"] >= MIN_ALL) & (df[f"{side}_fm_balls"] >= MIN_FM)].copy()
    d["n_all"], d["n_fm"] = d[f"{side}_all_balls"], d[f"{side}_fm_balls"]
    d["all"], d["fm"] = d[f"{side}_all"], d[f"{side}_fm"]
    d["assoc_share"] = 1 - d.n_fm / d.n_all
    d["assoc"] = np.where(d.n_all - d.n_fm >= 30,
                          (d["all"] * d.n_all - d.fm * d.n_fm) / (d.n_all - d.n_fm).replace(0, np.nan), np.nan)
    d["inflation"] = d["all"] - d.fm
    d["is_pak"] = d.is_pakistani
    return d.sort_values("inflation", ascending=False).reset_index(drop=True)


bat, bowl = prep("bat"), prep("bowl")

# ---------------------------------------------------------------- chart

def panel(ax, d, side):
    unit = "runs above average /100 balls" if side == "bat" else "runs saved /24 balls"
    lim = (min(d.fm.min(), d["all"].min()) - 2, max(d.fm.max(), d["all"].max()) + 2)
    ax.plot(lim, lim, color=GRAY, linewidth=1, linestyle=(0, (3, 3)), zorder=1)
    ax.scatter(d.fm, d["all"], s=20 + 300 * d.assoc_share, color=BLUE, alpha=0.5, edgecolor="white",
               linewidth=0.8, zorder=2)
    top = d.head(6)
    ax.scatter(top.fm, top["all"], s=20 + 300 * top.assoc_share, color=ORANGE, edgecolor="white",
               linewidth=0.8, zorder=3)
    label_points(ax, top, "fm", "all", "player_name")
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_xlabel(f"Against full members only ({unit})")
    ax.set_ylabel("Against all teams")
    ax.grid(color=GRID, linewidth=0.8, zorder=0)
    ax.text(lim[1] - 0.5, lim[1] - 0.5, "Same against\nany opposition", color=INK_2, fontsize=8, ha="right", va="top")
    ax.text(lim[0] + 0.5, lim[1] - 0.5, "Above the line:\nrecord helped by\nweaker teams", color=INK_2,
            fontsize=8, ha="left", va="top")


for side, d, title in [("bat", bat, "batters"), ("bowl", bowl, "bowlers")]:
    fig, ax = plt.subplots(figsize=(7.4, 6.6))
    panel(ax, d, side)
    style(ax, f"Weak-opposition inflation: {title}",
          f"PSL players' T20I records, era-adjusted. Bigger dot = more balls against associates; "
          f"orange = most inflated")
    save(fig, f"06_weak_opposition_{side}.png",
         f"PSL players with {MIN_ALL}+ T20I balls ({MIN_FM}+ against full members).")

# ---------------------------------------------------------------- write-up

def table(d, side, n=10):
    unit = "RAA/100" if side == "bat" else "Saved/24"
    lines = [f"| Player | T20I team(s) | T20I balls | vs associates (share) | {unit}: all | vs full members | "
             f"vs associates | Inflation |", "|---|---|---|---|---|---|---|---|"]
    for r in d.head(n).itertuples():
        assoc = "-" if np.isnan(r.assoc) else f"{r.assoc:+.1f}"
        lines.append(f"| {r.player_name} | {r.t20i_teams_alpha or '-'} | {r.n_all:,.0f} | {r.assoc_share:.0%} | {r.all:+.1f} | "
                     f"{r.fm:+.1f} | {assoc} | **{r.inflation:+.1f}** |")
    return "\n".join(lines)


def group_line(d):
    g = d.groupby("is_pak").agg(players=("player_id", "size"), share=("assoc_share", "median"),
                                infl=("inflation", "median"))
    pk, ov = g.loc[True], g.loc[False]
    return pk, ov


bpk, bov = group_line(bat)
wpk, wov = group_line(bowl)

md = f"""# Insight 6: The weak-opposition inflation index

*Data to {as_of()}. Generated by `analysis/insight_06_weak_opposition.py`.*

## Headline

**For most PSL players, associate-nation matches barely change their T20I record.** The typical batter's
record is inflated by **{bat.inflation.median():+.1f} runs per 100 balls**, and the typical bowler's by
**{bowl.inflation.median():+.2f} runs per 4 overs**. Only {int((bat.assoc_share > 0.2).sum())} of {len(bat)} batters faced more than 20% of their T20I
balls against associates.

**A few records lean on weaker teams much more**, led by **{bat.player_name[0]}** ({bat.inflation[0]:+.1f} runs per 100
balls, {bat.assoc_share[0]:.0%} of balls against associates) and, among bowlers, **{bowl.player_name[0]}** ({bowl.inflation[0]:+.1f} per 4
overs, {bowl.assoc_share[0]:.0%}).

**Pakistan vs overseas PSL players** (medians):

| | Players | Balls vs associates | Inflation |
|---|---|---|---|
| Pakistani batters | {int(bpk.players)} | {bpk.share:.0%} | {bpk.infl:+.1f} per 100 balls |
| Overseas batters | {int(bov.players)} | {bov.share:.0%} | {bov.infl:+.1f} per 100 balls |
| Pakistani bowlers | {int(wpk.players)} | {wpk.share:.0%} | {wpk.infl:+.2f} per 4 overs |
| Overseas bowlers | {int(wov.players)} | {wov.share:.0%} | {wov.infl:+.2f} per 4 overs |

![Batters](06_weak_opposition_bat.png)

## Most inflated batters

{table(bat, 'bat')}

## Most inflated bowlers

{table(bowl, 'bowl')}

![Bowlers](06_weak_opposition_bowl.png)

## Least inflated (did better against the full members)

{table(bat.iloc[::-1].reset_index(drop=True), 'bat', 5)}

{table(bowl.iloc[::-1].reset_index(drop=True), 'bowl', 5)}

## How to read this
- **Impact** is era- and phase-adjusted: runs above an average T20I batter per 100 balls on the same
  kind of balls (same year and phase), or runs saved per 4 overs for bowlers.
- **Inflation** = impact against all teams minus impact against full members only. +5 means the
  player's overall record looks 5 runs per 100 balls better than it does against the top 12 sides.
- Because the T20I average includes associate matches, scoring against full members is slightly
  below the T20I average for almost everyone. That's why the typical inflation isn't zero; compare
  a player with the median rather than with zero.

## Link with Insight 2
Removing associate matches made almost no difference to how well PSL numbers predict T20I numbers.
This insight explains why: for most players in our study, associate games are a small part of
their record.

## Caveats
- **Afghanistan matches are missing** (withheld by Cricsheet), and Afghanistan is an ICC full member.
  So the "full members only" numbers leave out a strong side.
- Associate teams range from near-full-member strength to very weak; they are grouped together here.
- **Players who switched countries** (e.g. Asif Ali: Pakistan, then Bahrain; David Wiese: South
  Africa, then Namibia) played many associate matches *for* an associate side, which isn't the same
  as a full-member player padding his record. Their inflation says more about the move than about
  the player.
- Players from associate nations themselves (who play mostly associates) are rare in the PSL, but
  the few in this pool have very high associate shares by necessity.
"""
(OUT / "06_weak_opposition.md").write_text(md, encoding="utf-8")
pd.concat([bat.assign(side="bat"), bowl.assign(side="bowl")]).to_csv(OUT / "data" / "06_weak_opposition.csv", index=False)
cols = ["player_name", "nationality", "n_all", "assoc_share", "all", "fm", "assoc", "inflation"]
print(len(bat), len(bowl), bat.inflation.median(), bowl.inflation.median())
print(bat[cols].head(10).round(2).to_string(index=False))
print(bowl[cols].head(10).round(2).to_string(index=False))
print(bpk, bov, wpk, wov, sep="\n")
