import streamlit as st

import data
import theme

rate = data.csv("01_exchange_rate")
bat = rate[(rate.side == "batting") & (rate.variant == "All T20Is")].iloc[0]
bowl = rate[(rate.side == "bowling") & (rate.variant == "All T20Is")].iloc[0]
wt = data.csv("02_what_translates")
wt = wt[wt.opposition == "All T20Is"]
best_bat = wt[wt.side == "Batting"].sort_values("spearman", ascending=False).iloc[0]
econ = wt[(wt.side == "Bowling") & (wt.stat == "Economy")].iloc[0]
b2m = data.csv("03_balls_to_meaning")
sr_k = b2m[(b2m.side == "bat") & (b2m.metric == "Strike rate")].iloc[0]
card = data.csv("10_report_card")
link = {s: g.adj_impact.corr(g.caps, method="spearman") for s, g in card.groupby("side")}
n = data.counts()

st.html(f"""
<section class="hero">
  <p class="hero-line">A PSL run is worth</p>
  <div class="hero-num">{int(bat.rate * 100)}%</div>
  <p class="hero-sub">of a T20 international run. That's the average across {int(bat.players)} batters who have
  faced enough balls in both (range {int(bat.lo * 100)}% to {int(bat.hi * 100)}%). For bowlers it runs the other way: a PSL economy
  rate shrinks to {bowl.rate:.0%} of itself in internationals.</p>
</section>
""")

st.html(f"""
<div class="finding">
  <div class="fig">{best_bat.spearman:.2f}</div>
  <div><h3>Dot balls carry over better than anything else</h3>
  <p>How often a batter fails to score in the PSL predicts his T20I dot-ball rate more closely than strike rate,
  average or boundaries do (1 would be a perfect match). For bowlers, economy carries over ({econ.spearman:.2f});
  bowling average barely does.</p></div>
</div>
<div class="finding">
  <div class="fig">{int(round(sr_k.k_half, -1))}<small>balls</small></div>
  <div><h3>Before a strike rate means anything</h3>
  <p>That's roughly where a batter's strike rate becomes as much skill as luck (nearer 200 on a wider pool of
  players): {sr_k.seasons_half:.1f} PSL seasons for a regular. One hot season is mostly noise.</p></div>
</div>
<div class="finding">
  <div class="fig"><div class="pair"><span>{link['bowl']:.2f}</span><small>bowlers</small><span>{link['bat']:.2f}</span><small>batters</small></div></div>
  <div><h3>Pakistan's selectors follow PSL bowling, not PSL batting tempo</h3>
  <p>The link between a Pakistani player's luck-adjusted PSL impact and his T20I caps: {link['bowl']:.2f} for bowlers,
  {link['bat']:.2f} for batters (1 would mean caps follow PSL impact exactly). Batters with high averages but ordinary tempo still win plenty of caps.</p></div>
</div>
""")

st.write("")
c1, c2, c3 = st.columns(3)
c1.page_link("views/exchange_rate.py", label="Convert a PSL strike rate")
c2.page_link("views/translation.py", label="See what carries over")
c3.page_link("views/report_card.py", label="Open the selector report card")

st.header("More findings")
more = [
    ("Weak-opposition inflation", "06_weak_opposition",
     "Games against associate nations barely change most PSL players' T20I records. The few that lean on them "
     "come from Zimbabwe, Ireland and Namibia, who play associates most."),
    ("The scoring revolution", "08_scoring_revolution",
     "PSL scoring has risen about a fifth since 2016, most of it in the powerplay. Every comparison here is "
     "adjusted for year and phase so a 2017 season isn't judged against 2025."),
    ("The tempo gap", "05_tempo_gap",
     "A few Pakistani openers slow down noticeably for their country, but across all top-order batters the gap "
     "is too small to call."),
]
for title, slug, text in more:
    st.html(f'<div class="finding" style="grid-template-columns:1fr"><div><h3>{title}</h3><p>{text} '
            f'<a href="{data.REPO}/blob/main/docs/insights/{slug}.md" target="_blank" '
            f'style="color:var(--t20i)">Full write-up</a></p></div></div>')

theme.note(f"{n['psl']:,} PSL matches and {n['t20i']:,} men's T20 internationals, ball by ball, from Cricsheet, "
           f"up to {data.as_of()}. Impact numbers compare every ball with the average for its competition, "
           "year and phase.")
