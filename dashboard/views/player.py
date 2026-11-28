import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data
import theme

st.title("Players")
theme.lede("Pick any PSL player to see his career numbers in the PSL and for his country, side by side.")

people = data.q("""
    select player_id, player_name, coalesce(t20i_team, nationality) as team, cricinfo_id, psl_matches,
           coalesce(t20i_matches, 0) as t20i_matches
    from marts.dim_player where psl_matches > 0
    order by psl_matches + coalesce(t20i_matches, 0) desc, player_name""")
labels = [f"{r.player_name}  ({r.team})" if isinstance(r.team, str) else r.player_name for r in people.itertuples()]
default = next((i for i, l in enumerate(labels) if l.startswith("Babar Azam")), 0)
pick = st.selectbox("Player", range(len(people)), index=default, format_func=lambda i: labels[i])
p = people.iloc[pick]
pid = p.player_id

link = (f'<a href="https://www.espncricinfo.com/cricketers/player-{p.cricinfo_id}" target="_blank">Cricinfo profile</a>'
        if isinstance(p.cricinfo_id, str) and p.cricinfo_id else "")
st.html(f'<div class="who"><span class="team">{p.team if isinstance(p.team, str) else ""}</span>'
        f'<span class="team">{int(p.psl_matches)} PSL matches, {int(p.t20i_matches)} T20 internationals</span>{link}</div>')

stats = data.q("select * from marts.fct_player_comp_stats where player_id = ?", (pid,))
ROW = {("psl", "all"): "PSL", ("t20i", "all"): "T20I (all teams)", ("t20i", "full_members"): "T20I (top 12 teams)"}
stats["Competition"] = [ROW.get((c, o)) for c, o in zip(stats.competition, stats.opposition)]
stats = stats.dropna(subset=["Competition"]).set_index("Competition").reindex(
    [v for v in ROW.values() if v in set(stats.Competition)])


def table(cols: dict, fmt: dict):
    t = stats[list(cols)].rename(columns=cols)
    for c, f in fmt.items():
        t[c] = t[c].map(lambda v: "-" if pd.isna(v) else f.format(v))
    st.dataframe(t, width="stretch")


if stats.bat_innings.fillna(0).sum() > 0:
    st.subheader("Batting")
    table({"bat_matches": "Matches", "bat_innings": "Innings", "not_outs": "Not out", "runs": "Runs",
           "hs_display": "Best", "batting_avg": "Average", "balls_faced": "Balls", "sr": "Strike rate",
           "hundreds": "100s", "fifties": "50s", "fours": "4s", "sixes": "6s"},
          {"Matches": "{:.0f}", "Innings": "{:.0f}", "Not out": "{:.0f}", "Runs": "{:,.0f}", "Average": "{:.2f}",
           "Balls": "{:,.0f}", "Strike rate": "{:.2f}", "100s": "{:.0f}", "50s": "{:.0f}", "4s": "{:.0f}",
           "6s": "{:.0f}"})
if stats.balls_bowled.fillna(0).sum() > 0:
    st.subheader("Bowling")
    table({"bowl_matches": "Matches", "bowl_innings": "Innings", "overs_display": "Overs", "runs_conceded": "Runs",
           "wickets": "Wickets", "best_figures": "Best", "bowling_avg": "Average", "economy": "Economy",
           "bowling_sr": "Balls per wicket", "four_w": "4 wkts", "five_w": "5 wkts"},
          {"Matches": "{:.0f}", "Innings": "{:.0f}", "Runs": "{:,.0f}", "Wickets": "{:.0f}", "Average": "{:.2f}",
           "Economy": "{:.2f}", "Balls per wicket": "{:.1f}", "4 wkts": "{:.0f}", "5 wkts": "{:.0f}"})
    theme.note("Economy = runs given away per over. Average = runs given away per wicket. "
               "4 wkts and 5 wkts = innings with four or five wickets.")

imp = data.q("""select competition, phase, balls_faced, raa_per_100, balls_bowled, runs_saved_per_24
                from marts.mart_player_impact
                where player_id = ? and opposition = 'all' and phase in ('powerplay', 'middle', 'death', 'all')""",
             (pid,))
PHASES = ["powerplay", "middle", "death", "all"]
NAMES = {"powerplay": "Overs 1-6", "middle": "Overs 7-15", "death": "Overs 16-20", "all": "Whole innings"}


def impact_chart(ball_col, val_col, title, unit, min_balls):
    d = imp[imp[ball_col].fillna(0) >= min_balls]
    if d.empty:
        return False
    st.subheader(title)
    fig = go.Figure()
    fig.add_vline(x=0, line=dict(color=theme.INK_3, width=1))
    for comp, colour, name in [("psl", theme.PSL, "PSL"), ("t20i", theme.T20I, "T20I")]:
        c = d[d.competition == comp].set_index("phase").reindex(PHASES).dropna(subset=[val_col])
        fig.add_trace(go.Scatter(
            x=c[val_col], y=[NAMES[i] for i in c.index], mode="markers", name=name,
            marker=dict(size=15, color=colour, line=dict(color=theme.CHALK, width=2)),
            customdata=c[ball_col], hovertemplate=f"{name}, %{{y}}: %{{x:+.1f}} {unit}"
                                                  "<br>%{customdata:,.0f} balls<extra></extra>"))
    fig.update_yaxes(categoryorder="array", categoryarray=[NAMES[p] for p in reversed(PHASES)], gridcolor=theme.RULE)
    fig.update_xaxes(title=unit, zeroline=False)
    theme.chart(fig, 300)
    return True


shown = impact_chart("balls_faced", "raa_per_100", "Batting: better or worse than average?",
                     "extra runs per 100 balls", 30)
shown |= impact_chart("balls_bowled", "runs_saved_per_24", "Bowling: better or worse than average?",
                      "runs saved per 4 overs", 30)
if shown:
    theme.note("Each dot compares the player with an average player in the same season and the same part of the "
               "innings, so a fast scorer from 2025 isn't flattered by today's bigger totals. Right of the line = "
               "better than average. Parts of the innings with fewer than 30 balls are left out.")
