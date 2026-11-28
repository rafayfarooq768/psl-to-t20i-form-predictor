import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import data
import theme

st.title("Players")
theme.lede("Career lines for anyone who has played in the PSL, laid out like a scorecard, with impact numbers that "
           "allow for era and phase.")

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
        f'<span class="team">{int(p.psl_matches)} PSL matches, {int(p.t20i_matches)} T20Is</span>{link}</div>')

stats = data.q("select * from marts.fct_player_comp_stats where player_id = ?", (pid,))
ROW = {("psl", "all"): "PSL", ("t20i", "all"): "T20I", ("t20i", "full_members"): "T20I v full members"}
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
    table({"bat_matches": "Mat", "bat_innings": "Inns", "not_outs": "NO", "runs": "Runs", "hs_display": "HS",
           "batting_avg": "Ave", "balls_faced": "BF", "sr": "SR", "hundreds": "100", "fifties": "50",
           "fours": "4s", "sixes": "6s"},
          {"Mat": "{:.0f}", "Inns": "{:.0f}", "NO": "{:.0f}", "Runs": "{:,.0f}", "Ave": "{:.2f}", "BF": "{:,.0f}",
           "SR": "{:.2f}", "100": "{:.0f}", "50": "{:.0f}", "4s": "{:.0f}", "6s": "{:.0f}"})
if stats.balls_bowled.fillna(0).sum() > 0:
    st.subheader("Bowling")
    table({"bowl_matches": "Mat", "bowl_innings": "Inns", "overs_display": "Overs", "runs_conceded": "Runs",
           "wickets": "Wkts", "best_figures": "BBI", "bowling_avg": "Ave", "economy": "Econ",
           "bowling_sr": "SR", "four_w": "4w", "five_w": "5w"},
          {"Mat": "{:.0f}", "Inns": "{:.0f}", "Runs": "{:,.0f}", "Wkts": "{:.0f}", "Ave": "{:.2f}",
           "Econ": "{:.2f}", "SR": "{:.2f}", "4w": "{:.0f}", "5w": "{:.0f}"})

imp = data.q("""select competition, phase, balls_faced, raa_per_100, balls_bowled, runs_saved_per_24
                from marts.mart_player_impact
                where player_id = ? and opposition = 'all' and phase in ('powerplay', 'middle', 'death', 'all')""",
             (pid,))
PHASES = ["powerplay", "middle", "death", "all"]
NAMES = {"powerplay": "Powerplay", "middle": "Middle overs", "death": "Death overs", "all": "All overs"}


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


shown = impact_chart("balls_faced", "raa_per_100", "Batting impact by phase", "runs per 100 balls above average", 30)
shown |= impact_chart("balls_bowled", "runs_saved_per_24", "Bowling impact by phase", "runs saved per 4 overs", 30)
if shown:
    theme.note("Each ball is compared with the average batter or bowler in the same competition, year and phase, "
               "so right of the line means better than average for that setting. Phases with fewer than 30 balls "
               "are left out. Small samples swing a lot: see how many balls a strike rate needs on the Findings page.")
