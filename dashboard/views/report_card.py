import streamlit as st

import data
import theme

st.title("Selector report card")
theme.lede("Pakistan's best PSL performers, next to how many times they've played for Pakistan since the PSL began "
           "in 2016. A top PSL performer with few caps is a selection question worth asking.")

card = data.csv("10_report_card")
c1, c2 = st.columns([1, 2])
side = c1.segmented_control("Show", ["Batters", "Bowlers"], default="Batters") or "Batters"
few = c2.toggle("Only players with 5 or fewer caps")
all_side = card[card.side == ("bat" if side == "Batters" else "bowl")].sort_values("rank")
link = all_side.adj_impact.corr(all_side.caps, method="spearman")
d = all_side[all_side.caps <= 5] if few else all_side
match = ("closely" if link >= 0.6 else "somewhat" if link >= 0.25 else "hardly at all")

theme.strip([("players", f"{len(all_side)}"),
             ("caps follow PSL form", match.capitalize()),
             ("of the top 15 have 5 or fewer caps", f"{int(((all_side['rank'] <= 15) & (all_side.caps <= 5)).sum())}")])

if side == "Batters":
    cols = {"rank": "Rank", "player_name": "Player", "balls": "PSL balls", "psl_avg": "PSL average",
            "psl_sr": "PSL strike rate", "impact": "Extra runs", "reliability": "Trust", "adj_impact": "Score",
            "caps": "Pakistan caps", "last_psl_year": "Last PSL"}
    impact_help = "Extra runs per 100 balls compared with an average batter in the same season and overs"
else:
    cols = {"rank": "Rank", "player_name": "Player", "balls": "PSL balls", "psl_econ": "PSL economy",
            "impact": "Runs saved", "reliability": "Trust", "adj_impact": "Score", "caps": "Pakistan caps",
            "last_psl_year": "Last PSL"}
    impact_help = "Runs saved per 4 overs compared with an average bowler in the same season and overs"

t = d[list(cols)].rename(columns=cols)
st.dataframe(
    t, hide_index=True, width="stretch", height=min(38 * len(t) + 40, 720),
    column_config={
        "PSL balls": st.column_config.NumberColumn(format="%d"),
        "PSL average": st.column_config.NumberColumn(format="%.1f"),
        "PSL strike rate": st.column_config.NumberColumn(format="%.1f"),
        "PSL economy": st.column_config.NumberColumn(format="%.2f"),
        "Extra runs": st.column_config.NumberColumn(format="%+.1f", help=impact_help),
        "Runs saved": st.column_config.NumberColumn(format="%+.1f", help=impact_help),
        "Trust": st.column_config.ProgressColumn(format="%.2f", min_value=0, max_value=1,
                                                 help="How much of the number is skill rather than a lucky patch. "
                                                      "More balls means more trust."),
        "Score": st.column_config.NumberColumn(format="%+.1f", help="The number times the trust. The table is "
                                                                     "ranked on this."),
        "Pakistan caps": st.column_config.NumberColumn(format="%d", help="T20 internationals since February 2016"),
        "Last PSL": st.column_config.NumberColumn(format="%d"),
    })

what = ("extra runs per 100 balls compared with an average batter" if side == "Batters"
        else "runs saved per 4 overs compared with an average bowler")
theme.note(f"How the ranking works: each player's PSL {what} from the same season and overs, then scaled down if "
           "he hasn't faced or bowled many balls, so one lucky season can't top the table. "
           + ("This measures how fast a batter scores, not how long he stays in, so steady accumulators with big "
              "averages can rank low and still have plenty of caps. Top-seven batters with 250+ PSL balls. "
              if side == "Batters" else "Bowlers with 250+ PSL balls. ")
           + "Click a column heading to sort.")
