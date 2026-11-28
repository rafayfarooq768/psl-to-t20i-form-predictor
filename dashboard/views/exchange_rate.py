import numpy as np
import plotly.graph_objects as go
import streamlit as st

import data
import theme


def wquantile(x, w, qs):
    o = np.argsort(x)
    x, w = np.asarray(x)[o], np.asarray(w)[o]
    c = (np.cumsum(w) - 0.5 * w) / w.sum()
    return np.interp(qs, c, x)


st.title("Exchange rate")
theme.lede("Type in a PSL number and see what it usually becomes in T20 internationals, based on every player "
           "who has done enough of both.")

rates = data.csv("01_exchange_rate")
c1, c2, c3 = st.columns([1.3, 1, 1])
side = c1.segmented_control("Convert", ["Batting strike rate", "Bowling economy"], default="Batting strike rate")
side = side or "Batting strike rate"
batting = side.startswith("Batting")
phase = c2.selectbox("Overs", ["All overs", "Powerplay (1-6)", "Middle (7-15)", "Death (16-20)"])
variant = {"All overs": "All T20Is", "Powerplay (1-6)": "Powerplay overs", "Middle (7-15)": "Middle overs",
           "Death (16-20)": "Death overs"}[phase]
if batting:
    value = c3.number_input("PSL strike rate", 60.0, 250.0, 140.0, step=5.0, format="%.1f")
else:
    value = c3.number_input("PSL economy (runs an over)", 4.0, 14.0, 8.0, step=0.25, format="%.2f")

r = rates[(rates.side == ("batting" if batting else "bowling")) & (rates.variant == variant)].iloc[0]
players = data.csv("01_batters" if batting else "01_bowlers")
p10, p90 = wquantile(players.ratio, players.w, [0.1, 0.9])
fmt = (lambda v: f"{v:.0f}") if batting else (lambda v: f"{v:.2f}")
unit = "strike rate" if batting else "economy"

st.html(f"""
<div class="board">
  <div class="cell"><p class="lab">PSL {unit}</p><div class="big psl">{fmt(value)}</div>
    <p class="rng">{phase.split(' (')[0].lower()}, {int(r.players)} players behind this rate</p></div>
  <div class="cell"><p class="lab">Expected T20I {unit}</p><div class="big t20i">{fmt(value * r.rate)}</div>
    <p class="rng">Typical player <b>{fmt(value * r.lo)}–{fmt(value * r.hi)}</b></p>
    <p class="rng">8 in 10 players <b>{fmt(value * p10)}–{fmt(value * p90)}</b></p></div>
</div>
""")
theme.note(f"Exchange rate {r.rate:.3f} (95% range {r.lo:.3f} to {r.hi:.3f}): each player's T20I "
           f"{'runs per ball' if batting else 'runs conceded per ball'} divided by his PSL figure, averaged with more "
           "weight on players with more balls in both. The typical-player range is how sure we are of that average; "
           "the 8-in-10 range is how much individual players differ from it, which is much wider. "
           "The 8-in-10 range uses all overs.")

st.header("Every player behind the number")
x = players.psl_rpb * (100 if batting else 6)
y = players.t20i_rpb * (100 if batting else 6)
lo, hi = float(min(x.min(), y.min())) * 0.95, float(max(x.max(), y.max())) * 1.03
line = np.array([lo, hi])
fig = go.Figure()
fig.add_trace(go.Scatter(x=line, y=line, mode="lines", line=dict(color=theme.INK_3, width=1, dash="dot"),
                         name="Same in both", hoverinfo="skip"))
fig.add_trace(go.Scatter(x=line, y=line * r.rate, mode="lines", line=dict(color=theme.INK, width=2),
                         name=f"Exchange rate ({r.rate:.3f})", hoverinfo="skip"))
fig.add_trace(go.Scatter(
    x=x, y=y, mode="markers", name="Players",
    marker=dict(size=np.clip(np.sqrt(players.w) / 1.6, 6, 22), color=theme.T20I, opacity=0.55,
                line=dict(color=theme.CHALK, width=1.5)),
    customdata=np.c_[players.player_name, players.t20i_team, players.psl_balls, players.t20i_balls],
    hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>PSL %{x:.1f}, T20I %{y:.1f}"
                  "<br>%{customdata[2]:,.0f} PSL balls, %{customdata[3]:,.0f} T20I balls<extra></extra>"))
fig.add_trace(go.Scatter(x=[value], y=[value * r.rate], mode="markers", name="Your number",
                         marker=dict(size=16, color=theme.PSL, line=dict(color=theme.CHALK, width=2.5)),
                         hovertemplate="Your number: PSL %{x:.1f} → T20I %{y:.1f}<extra></extra>"))
lab = "strike rate" if batting else "economy"
fig.update_xaxes(title=f"PSL {lab}", range=[lo, hi])
fig.update_yaxes(title=f"T20I {lab}", range=[lo, hi])
theme.chart(fig, 520)
theme.note("Bigger dots = more balls in both competitions. Above the dotted line = better in T20Is for batters, "
           "worse for bowlers. Afghanistan's T20Is are missing from the source data, so players such as Rashid "
           "Khan don't have enough international balls to appear here.")
