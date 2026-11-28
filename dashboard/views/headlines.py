import streamlit as st

import data
import theme

rate = data.csv("01_exchange_rate")
bat = rate[(rate.side == "batting") & (rate.variant == "All T20Is")].iloc[0]
bowl = rate[(rate.side == "bowling") & (rate.variant == "All T20Is")].iloc[0]
wt = data.csv("02_what_translates")
wt = wt[wt.opposition == "All T20Is"]
best_bat = wt[wt.side == "Batting"].sort_values("spearman", ascending=False).iloc[0]
card = data.csv("10_report_card")
link = {s: g.adj_impact.corr(g.caps, method="spearman") for s, g in card.groupby("side")}
n = data.counts()

st.html(f"""
<section class="hero">
  <p class="hero-line">A PSL run is worth</p>
  <div class="hero-num">{int(bat.rate * 100)}%</div>
  <p class="hero-sub">of an international run. A batter who strikes at 150 in the PSL usually strikes at about
  {150 * bat.rate:.0f} for his country. Bowlers get a little cheaper: a bowler going at 8 an over in the PSL usually
  goes at about {8 * bowl.rate:.1f} in T20 internationals.</p>
</section>
""")

st.html(f"""
<div class="finding">
  <div class="fig words">Dot balls</div>
  <div><h3>The habit that carries over best</h3>
  <p>Batters who play out lots of dot balls in the PSL do the same for their country. That carries over more
  reliably than strike rate, average or boundaries. For bowlers, economy carries over well; wicket-taking much less so.</p></div>
</div>
<div class="finding">
  <div class="fig words">2 seasons</div>
  <div><h3>Don't judge a batter on one hot season</h3>
  <p>A strike rate needs about 200 to 300 balls, roughly two PSL seasons, before it shows real skill rather than
  luck. One great season on its own is mostly a lucky streak.</p></div>
</div>
<div class="finding">
  <div class="fig words">Bowlers yes, batters no</div>
  <div><h3>What Pakistan's selectors seem to reward</h3>
  <p>Pakistani bowlers who do well in the PSL tend to get more Pakistan caps. For batters there's almost no
  connection between scoring quickly in the PSL and getting picked ({link['bat']:.2f} on a scale where 1 means
  a perfect match, against {link['bowl']:.2f} for bowlers). Batters with big averages but steady scoring rates still win
  plenty of caps.</p></div>
</div>
""")

st.write("")
c1, c2, c3 = st.columns(3)
c1.page_link("views/exchange_rate.py", label="Convert a PSL strike rate")
c2.page_link("views/translation.py", label="See which stats carry over")
c3.page_link("views/report_card.py", label="See who's been overlooked")

st.header("More findings")
more = [
    ("Do easy games pad records?", "06_weak_opposition",
     "Hardly. Games against smaller cricket nations make up a small part of most PSL players' international "
     "records. The players who rely on them most are from Zimbabwe, Ireland and Namibia, who play those teams often."),
    ("Scoring has exploded", "08_scoring_revolution",
     "PSL teams score about a fifth faster than in 2016, mostly in the first six overs. So this site compares every "
     "player with others from the same season, not across eras."),
    ("Do Pakistan's openers slow down for their country?", "05_tempo_gap",
     "A few do, sharply. But across all of Pakistan's top-order batters the difference from overseas players is "
     "too small to be sure about."),
]
for title, slug, text in more:
    st.html(f'<div class="finding" style="grid-template-columns:1fr"><div><h3>{title}</h3><p>{text} '
            f'<a href="{data.REPO}/blob/main/docs/insights/{slug}.md" target="_blank" '
            f'style="color:var(--t20i)">Read more</a></p></div></div>')

theme.note(f"Based on {n['psl']:,} PSL matches and {n['t20i']:,} men's T20 internationals, every ball, from "
           f"Cricsheet, up to {data.as_of()}.")
