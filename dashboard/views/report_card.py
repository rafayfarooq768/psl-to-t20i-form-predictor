import streamlit as st

import data
import theme

st.title("Selector report card")
theme.lede("Pakistani players ranked by luck-adjusted PSL impact, next to how many T20I caps they've had since "
           "the PSL began in February 2016. Where the two disagree is where the selection debates are.")

card = data.csv("10_report_card")
c1, c2 = st.columns([1, 2])
side = c1.segmented_control("Show", ["Batters", "Bowlers"], default="Batters") or "Batters"
few = c2.toggle("Only players with 5 or fewer caps")
d = card[card.side == ("bat" if side == "Batters" else "bowl")].sort_values("rank")
link = d.adj_impact.corr(d.caps, method="spearman")
if few:
    d = d[d.caps <= 5]

theme.strip([("players", f"{len(card[card.side == ('bat' if side == 'Batters' else 'bowl')])}"),
             ("link between impact and caps", f"{link:.2f}"),
             ("in the top 15 with 5 or fewer caps", f"{int(((d['rank'] <= 15) & (d.caps <= 5)).sum())}")])

if side == "Batters":
    cols = {"rank": "Rank", "player_name": "Player", "balls": "PSL balls", "psl_avg": "PSL ave",
            "psl_sr": "PSL SR", "impact": "Impact", "reliability": "Reliability", "adj_impact": "Adjusted",
            "caps": "T20I caps", "last_psl_year": "Last PSL"}
    unit = "runs per 100 balls above average"
else:
    cols = {"rank": "Rank", "player_name": "Player", "balls": "PSL balls", "psl_econ": "PSL econ",
            "impact": "Impact", "reliability": "Reliability", "adj_impact": "Adjusted", "caps": "T20I caps",
            "last_psl_year": "Last PSL"}
    unit = "runs saved per 4 overs"

t = d[list(cols)].rename(columns=cols)
st.dataframe(
    t, hide_index=True, width="stretch", height=min(38 * len(t) + 40, 720),
    column_config={
        "PSL balls": st.column_config.NumberColumn(format="%d"),
        "PSL ave": st.column_config.NumberColumn(format="%.1f"),
        "PSL SR": st.column_config.NumberColumn(format="%.1f"),
        "PSL econ": st.column_config.NumberColumn(format="%.2f"),
        "Impact": st.column_config.NumberColumn(format="%+.1f", help=unit),
        "Reliability": st.column_config.ProgressColumn(format="%.2f", min_value=0, max_value=1,
                                                       help="How much of the impact is skill rather than luck"),
        "Adjusted": st.column_config.NumberColumn(format="%+.1f", help="Impact × reliability"),
        "T20I caps": st.column_config.NumberColumn(format="%d"),
        "Last PSL": st.column_config.NumberColumn(format="%d"),
    })

theme.note(f"Impact is in {unit}, compared with the average player in the same year and phase. Reliability "
           "shrinks small samples towards zero, so one hot season doesn't top the table. Batting impact measures "
           "scoring tempo only, not staying in, which is why classic anchors with big PSL averages can rank low "
           "and still have many caps. Batters are those who usually bat in the top seven; at least 250 PSL balls. "
           "Click a column header to sort.")
