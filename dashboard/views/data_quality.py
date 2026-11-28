import streamlit as st

import data
import theme

st.title("Data quality")
theme.lede("Numbers are only worth something if you can trust them. Every refresh runs these checks, and the "
           "dashboard only updates if all of them pass.")

tests = data.test_results()
gr = data.golden_record()
edges = data.edge_cases()
n = data.counts()

passed = 0 if tests is None else int(tests.status.isin(["pass", "success"]).sum())
total = 0 if tests is None else len(tests)
theme.strip([("checks passing", f"{passed} of {total}" if total else "not run"),
             ("cricket edge cases handled", f"{len(edges)}"),
             ("players checked against Cricinfo", f"{gr.Player.nunique() if not gr.empty else 0}"),
             ("deliveries", f"{n['deliveries']:,}")])

t1, t2, t3, t4 = st.tabs(["Checks", "Checked against Cricinfo", "Edge cases", "What's missing"])

with t1:
    if tests is None:
        theme.note("No test results yet. Run the pipeline to produce them.")
    else:
        theme.note(f"Last run {tests.attrs['generated_at']}. Rule checks test cricket's scoring laws on every ball "
                   "(runs add up, no more than 10 dismissals, no wicket off a free hit except run outs, and more). "
                   "Schema tests check keys, links and allowed values. The unit test checks free-hit logic on a "
                   "hand-made over.")
        view = tests.assign(result=tests.status.map({"pass": "Passed", "success": "Passed", "warn": "Warning",
                                                      "fail": "Failed", "error": "Error"}))
        st.dataframe(view[["kind", "test", "result", "failures"]].sort_values(["kind", "test"]),
                     hide_index=True, width="stretch", height=420,
                     column_config={"kind": "Type", "test": "Check", "result": "Result",
                                    "failures": st.column_config.NumberColumn("Rows failing", format="%d")})

with t2:
    theme.note("Ten players' career figures from this pipeline, side by side with ESPNcricinfo's. Every difference "
               "has a known cause: Afghanistan T20Is missing from the source, matches abandoned without a ball "
               "(Cricinfo counts them as played), one PSL match missing from the source, and Cricinfo cutting off "
               "decimals where we round.")
    if not gr.empty:
        st.dataframe(gr, hide_index=True, width="stretch", height=460)

with t3:
    theme.note("Cricket scoring has plenty of awkward cases: wides that aren't balls faced, byes off no-balls, "
               "free hits, retired batters, rain-reduced chases, players listed twice or two players sharing one ID. "
               "Each is written down and handled in the pipeline.")
    st.dataframe(edges, hide_index=True, width="stretch", height=460,
                 column_config={"id": "ID", "case": "Case", "how it shows in the data": "How it shows in the data"})

with t4:
    st.html("""
<div class="finding" style="grid-template-columns:1fr"><div>
<h3>Afghanistan's matches</h3>
<p>Cricsheet, the source of this data, has withheld every match involving Afghanistan since November 2024, in
support of Afghan women cricketers, who have not been allowed to play
(<a href="https://cricsheet.org/" target="_blank" style="color:var(--t20i)">cricsheet.org</a>). That is about 166
men's T20 internationals missing here.</p>
<p style="margin-top:.6rem">It is a real loss for this project. Rashid Khan, Mohammad Nabi, Mujeeb Ur Rahman,
Rahmanullah Gurbaz, Naveen-ul-Haq and Noor Ahmad have lit up the PSL, and Afghanistan's rise from associate
nation to World Cup semi-finalists is one of the best stories in the game. Their PSL records are all here; their
international records will come back when the data does. We hope it's soon, and that every Afghan cricketer,
men and women alike, gets to play.</p>
</div></div>
<div class="finding" style="grid-template-columns:1fr"><div>
<h3>Other gaps</h3>
<p>One 2016 PSL match has no file at source. Matches abandoned without a ball aren't recorded. Bowling type
(pace or spin) isn't in the data, so there's no matchup analysis. And only players who were picked for their
country can be compared at all, which means everything here describes players selectors already rated.</p>
</div></div>
""")
