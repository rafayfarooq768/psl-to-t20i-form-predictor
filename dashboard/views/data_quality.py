import re

import streamlit as st

import data
import theme

st.title("Data quality")
theme.lede("Can you trust these numbers? Every time the data is refreshed, it has to pass every check below "
           "before this site updates.")

tests = data.test_results()
gr = data.golden_record()
edges = data.edge_cases()
n = data.counts()

passed = 0 if tests is None else int(tests.status.isin(["pass", "success"]).sum())
total = 0 if tests is None else len(tests)
theme.strip([("checks passing", f"{passed} of {total}" if total else "not run"),
             ("tricky cricket situations handled", f"{len(edges)}"),
             ("players checked against Cricinfo", f"{gr.Player.nunique() if not gr.empty else 0}"),
             ("balls in the data", f"{n['deliveries']:,}")])

t1, t2, t3, t4 = st.tabs(["Checks", "Compared with Cricinfo", "Tricky situations", "What's missing"])


TABLES = {
    "int_deliveries_enriched": "ball-by-ball data", "stg_deliveries": "ball-by-ball data", "stg_innings": "innings",
    "stg_matches": "matches", "stg_fielders": "fielding records", "stg_wickets": "wickets", "dim_match": "matches",
    "dim_player": "players", "fct_league_baselines": "season averages", "fct_player_phase_stats": "stats by overs",
    "int_fielding_innings": "fielding innings", "int_bowling_innings": "bowling innings",
    "int_batting_innings": "batting innings", "mart_player_impact": "player ratings",
    "fct_player_comp_stats": "career stats", "fct_player_year_stats": "season stats",
    "mart_psl_vs_t20i": "PSL vs T20I comparison",
}
RULES = {
    "no_parse_issues": "Every match file was read without errors",
    "chase_consistency": "Chase results agree with the target",
    "margin_consistency": "Winning margins agree with the scores",
    "match_types": "Only men's T20 matches are included",
    "extras_add_up": "Extras add up on every ball",
    "runs_add_up": "Runs add up on every ball",
    "legal_balls_per_over": "Six legal balls in every over",
    "max_10_dismissals": "No side loses more than 10 wickets",
    "player_id_splits_applied": "Two players sharing one ID are kept apart",
    "no_awarded_in_stats": "Awarded matches are left out of the stats",
    "no_illegal_free_hit_wickets": "Nobody is bowled or caught off a free hit",
    "no_super_over_in_stats": "Super overs are left out of the stats",
    "free_hit_matches_reference": "Free hits follow every no-ball",
    "bowler_over_limit": "No bowler bowls more than 4 overs",
    "bowling_reconciles": "Bowling career totals match the innings",
    "batting_reconciles": "Batting career totals match the innings",
    "batting_positions": "Batting positions run from 1 to 11",
    "strike_rate_range": "Strike rates stay in a sensible range",
    "free_hit_chain": "A free hit carries on if the free-hit ball is a wide or no-ball",
}
COLUMNS = {"phase": "part of the innings", "team1": "first team", "team2": "second team", "non_striker_id": "non-striker",
           "match_dt": "match date", "bat_runs_per_ball": "runs per ball", "pp_source": "powerplay source",
           "is_free_hit": "free-hit flag", "runs_total": "runs off a ball", "noballs": "no-ball count",
           "kind": "dismissal type", "player_out_id": "dismissed batter", "balls_per_over": "balls per over",
           "competition": "competition", "opposition": "opposition"}
PATTERNS = [
    ("dbt_utils_unique_combination_of_columns_", "No duplicate {t}"),
    ("dbt_utils_accepted_range_", "{c} always within a sensible range ({t})"),
    ("accepted_values_", "{c} always an allowed value ({t})"),
    ("relationships_", "Every {t} record points to a real {c}"),
    ("not_null_", "No missing {c} ({t})"),
    ("unique_", "No duplicate {c} ({t})"),
]


def readable(name: str) -> str:
    key = name[len("assert_"):] if name.startswith("assert_") else name
    if key in RULES:
        return RULES[key]
    for prefix, template in PATTERNS:
        if name.startswith(prefix):
            rest = name[len(prefix):]
            table = max((t for t in TABLES if rest.startswith(t + "_")), key=len, default=None)
            if table is None:
                break
            col = rest[len(table) + 1:].split("__")[0]
            col = COLUMNS.get(col, col.replace("_id", "").replace("_", " "))
            s = template.format(t=TABLES[table], c=col)
            return s[:1].upper() + s[1:]
    s = name.replace("_", " ")
    return s[:1].upper() + s[1:]


with t1:
    if tests is None:
        theme.note("No results yet. Run the pipeline to produce them.")
    else:
        theme.note(f"Last run {tests.attrs['generated_at']}. Cricket rule checks test the laws of the game on every "
                   "ball: the runs add up, no side loses more than 10 wickets, nobody is bowled or caught off a free "
                   "hit, and career totals match the innings they came from. Data checks make sure nothing is "
                   "missing, duplicated or out of range. The test case runs the free-hit logic on a made-up over "
                   "where the right answer is known.")
        kind = {"rule check": "Cricket rule", "schema test": "Data check", "unit test": "Test case"}
        view = tests.assign(type=tests.kind.map(kind), check=tests.test.map(readable),
                            result=tests.status.map({"pass": "Passed", "success": "Passed", "warn": "Warning",
                                                     "fail": "Failed", "error": "Error"}))
        st.dataframe(view[["type", "check", "result"]].sort_values(["type", "check"]),
                     hide_index=True, width="stretch", height=420,
                     column_config={"type": "Type", "check": "Check", "result": "Result"})

with t2:
    theme.note("Ten players' career figures from this site next to ESPNcricinfo's. Runs, wickets, best scores and "
               "catches match exactly. The small differences that remain all have known reasons: Afghanistan "
               "matches are missing from the data, Cricinfo counts matches washed out before a ball was bowled, one "
               "2016 PSL match is missing, and Cricinfo cuts decimals off where this site rounds them.")
    if not gr.empty:
        st.dataframe(gr, hide_index=True, width="stretch", height=460)

with t3:
    theme.note("Cricket scoring has plenty of awkward situations: wides don't count as balls faced, byes off a "
               "no-ball, free hits, batters retiring hurt, rain-shortened chases, and even two different players "
               "sharing one ID (Asif Ali of Pakistan and Asif Ali of Bahrain). Each one is written down and handled.")
    st.dataframe(edges, hide_index=True, width="stretch", height=460,
                 column_config={"id": "ID", "case": "Situation", "how it shows in the data": "How it appears"})

with t4:
    st.html("""
<div class="finding" style="grid-template-columns:1fr"><div>
<h3>Afghanistan's matches</h3>
<p>Cricsheet, where this data comes from, has held back every match involving Afghanistan since November 2024,
in support of Afghan women cricketers, who have not been allowed to play
(<a href="https://cricsheet.org/" target="_blank" style="color:var(--t20i)">cricsheet.org</a>). That is about 166
men's T20 internationals missing here.</p>
<p style="margin-top:.6rem">It is a real loss for this project. Rashid Khan, Mohammad Nabi, Mujeeb Ur Rahman,
Rahmanullah Gurbaz, Naveen-ul-Haq and Noor Ahmad have lit up the PSL, and Afghanistan's rise from a small
cricket nation to World Cup semi-finalists is one of the best stories in the game. Their PSL records are all here;
their international records will come back when the data does. We hope it's soon, and that every Afghan
cricketer, men and women alike, gets to play.</p>
</div></div>
<div class="finding" style="grid-template-columns:1fr"><div>
<h3>Other gaps</h3>
<p>One 2016 PSL match is missing from the source. Matches washed out before a ball was bowled aren't recorded.
The data doesn't say whether a bowler is pace or spin. And we can only compare players who were picked for their
country, so everything here is about players selectors already rated.</p>
</div></div>
""")
