import numpy as np
import plotly.graph_objects as go
import streamlit as st

import data
import theme

st.title("What carries over")
theme.lede("If a player is good at something in the PSL, is he good at it for his country too? Each dot is a "
           "player: left to right is his PSL number, bottom to top his international number. A tight rising band "
           "of dots means that skill carries over.")

BAT = {"Strike rate": "sr", "Runs above average (per 100 balls)": "raa_per_100",
       "Boundary %": "boundary_pct", "Dot ball %": "dot_pct_faced", "Batting average": "batting_avg"}
BOWL = {"Economy": "economy", "Runs saved (per 4 overs)": "runs_saved_per_24",
        "Dot ball %": "dot_pct_bowled", "Bowling average": "bowling_avg",
        "Balls per wicket": "bowling_sr", "Wides and no-balls (per 100 balls)": "extras_per_100"}

c1, c2, c3, c4 = st.columns([1, 1.6, 1.2, 1.2])
side = c1.segmented_control("Players", ["Batters", "Bowlers"], default="Batters") or "Batters"
metrics = BAT if side == "Batters" else BOWL
label = c2.selectbox("Stat", list(metrics))
opp = c3.segmented_control("Internationals against", ["All teams", "Top 12 teams"], default="All teams") or "All teams"
min_balls = c4.slider("At least this many balls in each", 100, 1000, 200, step=50)

col = metrics[label]
t = "t20i" if opp == "All teams" else "t20i_fm"
balls = "balls_faced" if side == "Batters" else "balls_bowled"
df = data.q(f"""
    select player_name, t20i_team, is_pakistani, psl_{balls} as psl_balls, {t}_{balls} as t20i_balls,
           psl_{col} as x, {t}_{col} as y
    from marts.mart_psl_vs_t20i
    where psl_{balls} >= ? and {t}_{balls} >= ? and psl_{col} is not null and {t}_{col} is not null""",
            (min_balls, min_balls))

if len(df) < 5:
    st.info("Fewer than 5 players have that many balls. Move the slider left to see more.")
    st.stop()

rho = df.x.corr(df.y, method="spearman")
verdict = ("Strongly" if rho >= 0.6 else "Fairly well" if rho >= 0.4 else "Weakly" if rho >= 0.2 else "Hardly at all")
slope, icpt = np.polyfit(df.x, df.y, 1)
pak = df[df.is_pakistani]
theme.strip([("carries over", verdict), ("players", f"{len(df)}"), ("from Pakistan", f"{len(pak)}")])

lo = float(min(df.x.min(), df.y.min()))
hi = float(max(df.x.max(), df.y.max()))
pad = (hi - lo) * 0.05
rng = [lo - pad, hi + pad]
fig = go.Figure()
fig.add_trace(go.Scatter(x=rng, y=rng, mode="lines", name="Same in both", hoverinfo="skip",
                         line=dict(color=theme.INK_3, width=1, dash="dot")))
fig.add_trace(go.Scatter(x=rng, y=[slope * v + icpt for v in rng], mode="lines", name="Overall trend",
                         hoverinfo="skip", line=dict(color=theme.INK, width=2)))
for name, d, colour in [("Overseas", df[~df.is_pakistani], theme.OTHER), ("Pakistan", pak, theme.PAK)]:
    fig.add_trace(go.Scatter(
        x=d.x, y=d.y, mode="markers", name=name,
        marker=dict(size=np.clip(np.sqrt(np.minimum(d.psl_balls, d.t20i_balls)) / 2.2, 6, 20), color=colour,
                    opacity=0.85, line=dict(color=theme.CHALK, width=1.5)),
        customdata=np.c_[d.player_name, d.t20i_team.fillna(""), d.psl_balls, d.t20i_balls],
        hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>PSL %{x:.2f}, T20I %{y:.2f}"
                      "<br>%{customdata[2]:,.0f} PSL balls, %{customdata[3]:,.0f} T20I balls<extra></extra>"))
fig.update_xaxes(title=f"PSL: {label.lower()}", range=rng)
fig.update_yaxes(title=f"T20I: {label.lower()}", range=rng)
theme.chart(fig, 600)

theme.note(f"\"Carries over\" asks a simple question: do the players who rank highest on this stat in the PSL also "
           f"rank highest for their country? Here the answer is {verdict.lower()} ({rho:.2f} on a scale from 0, "
           "no connection, to 1, the same order in both). Try dot ball % for batters and economy for bowlers: "
           "they carry over best. Bigger dots have more balls.")
