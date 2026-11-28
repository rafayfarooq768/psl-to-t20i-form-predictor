"""Design tokens, global CSS, Plotly template and small HTML building blocks.

Look: a cricket ground in daylight. Crease-chalk background, Pakistan bottle-green ink,
scoreboard numerals (Big Shoulders Display) and a plain, readable text face (Instrument Sans).
Data colours match the insight charts in docs/insights: PSL orange, international blue.
"""
from html import escape

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

CHALK = "#F4F6F1"      # page
CHALK_2 = "#E8ECE5"    # quiet bands, table stripes
RULE = "#D3DAD1"       # hairlines and grid
INK = "#10322A"        # text, the scoreboard
INK_2 = "#4F6259"      # secondary text
INK_3 = "#7D8C85"      # tertiary text, axes
PSL = "#EB6834"
T20I = "#2A78D6"
PAK = "#1BAF7A"
OTHER = "#A3AEA8"

FONTS = ("https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@600;700;800"
         "&family=Instrument+Sans:wght@400;500;600;700&display=swap")
DISPLAY = "'Big Shoulders Display', 'Arial Narrow', sans-serif"
TEXT = "'Instrument Sans', system-ui, sans-serif"

CSS = f"""
<style>
@import url('{FONTS}');
:root {{
  --chalk: {CHALK}; --chalk-2: {CHALK_2}; --rule: {RULE};
  --ink: {INK}; --ink-2: {INK_2}; --ink-3: {INK_3};
  --psl: {PSL}; --t20i: {T20I};
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
}}
html, body, .stApp, [data-testid="stAppViewContainer"] {{ background: var(--chalk); }}
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp button, .stApp td, .stApp th {{
  font-family: {TEXT}; color: var(--ink);
}}
.stApp p, .stApp li {{ line-height: 1.55; }}
[data-testid="stMainBlockContainer"] {{ max-width: 1120px; padding-top: 4.2rem; padding-bottom: 5rem; }}
[data-testid="stHeader"] {{ background: color-mix(in srgb, var(--chalk) 92%, transparent);
  border-bottom: 1px solid var(--rule); }}

h1, h2, h3 {{ font-family: {DISPLAY} !important; color: var(--ink) !important; letter-spacing: 0.005em; }}
h1 {{ font-size: 3.1rem !important; font-weight: 800 !important; line-height: 1.0 !important; }}
h2 {{ font-size: 2.0rem !important; font-weight: 700 !important; line-height: 1.05 !important;
      padding-top: 1.6rem !important; }}
h3 {{ font-size: 1.45rem !important; font-weight: 700 !important; }}

/* lead paragraph under a page title */
.lede {{ font-size: 1.12rem; color: var(--ink-2); max-width: 64ch; margin: 0.2rem 0 1.4rem; }}
.note {{ font-size: 0.86rem; color: var(--ink-3); max-width: 72ch; }}
.num  {{ font-family: {DISPLAY}; font-variant-numeric: tabular-nums; }}

/* hero (home page) */
.hero {{ padding: 0.4rem 0 2.2rem; border-bottom: 1px solid var(--rule); }}
.stApp .hero-line {{ font-family: {DISPLAY}; font-weight: 700; font-size: 2.6rem; line-height: 1; margin: 0; color: var(--ink); }}
.hero-num {{ font-family: {DISPLAY}; font-weight: 800; font-size: clamp(7rem, 22vw, 15rem); line-height: 0.82;
  letter-spacing: -0.01em; color: var(--ink); margin: 0.6rem 0 0.9rem; font-variant-numeric: tabular-nums;
  animation: rise 900ms var(--ease-out) both; }}
.hero-sub {{ font-size: 1.15rem; color: var(--ink-2); max-width: 58ch; margin: 0; }}
@keyframes rise {{ from {{ clip-path: inset(0 0 100% 0); transform: translateY(0.12em); }}
                   to   {{ clip-path: inset(0 0 0 0); transform: none; }} }}
@media (prefers-reduced-motion: reduce) {{ .hero-num {{ animation: none; }} }}

/* findings: a ruled list, figure on the left, sentence on the right */
.finding {{ display: grid; grid-template-columns: minmax(150px, 220px) 1fr; gap: 1.6rem;
  padding: 1.6rem 0 1.4rem; border-bottom: 1px solid var(--rule); align-items: start; }}
.finding .fig {{ font-family: {DISPLAY}; font-weight: 800; font-size: 3.6rem; line-height: 0.9; color: var(--ink);
  font-variant-numeric: tabular-nums; }}
.finding .fig.words {{ font-size: 2.5rem; line-height: 0.95; }}
.finding .fig .pair {{ display: grid; grid-template-columns: auto 1fr; gap: 0.1rem 0.5rem;
  align-items: baseline; }}
.finding .fig small {{ font-size: 1.4rem; font-weight: 700; color: var(--ink-2); margin-left: 0.15rem; }}
.finding h3 {{ margin: 0.15rem 0 0.35rem; padding: 0 !important; font-size: 1.5rem !important; }}
.finding p {{ margin: 0; color: var(--ink-2); max-width: 62ch; }}
@media (max-width: 640px) {{ .finding {{ grid-template-columns: 1fr; gap: 0.4rem; }} }}

/* the scoreboard (exchange-rate converter) */
.board {{ background: var(--ink); color: var(--chalk); border-radius: 6px; padding: 1.6rem 1.8rem 1.5rem;
  display: grid; grid-template-columns: 1fr 1fr; gap: 0 2rem; }}
.board .cell {{ border-top: 1px solid rgba(244,246,241,0.18); padding-top: 0.7rem; }}
.board .lab {{ font-size: 0.95rem; color: rgba(244,246,241,0.72); margin: 0; }}
.board .big {{ font-family: {DISPLAY}; font-weight: 800; font-size: clamp(4.5rem, 11vw, 7.5rem); line-height: 0.9;
  font-variant-numeric: tabular-nums; margin: 0.3rem 0 0.2rem; }}
.board .big.psl {{ color: #FF9A6B; }}
.board .big.t20i {{ color: #8CC0FF; }}
.board .rng {{ font-size: 0.98rem; color: rgba(244,246,241,0.85); margin: 0.15rem 0 0; }}
.board .rng b {{ font-family: {DISPLAY}; font-size: 1.35rem; font-weight: 700; color: var(--chalk); }}
@media (max-width: 640px) {{ .board {{ grid-template-columns: 1fr; gap: 1rem; }} }}

/* career lines */
.who {{ display: flex; flex-wrap: wrap; gap: 0.3rem 1.4rem; align-items: baseline; margin: 0.2rem 0 0.6rem; }}
.who .team {{ font-size: 1.05rem; color: var(--ink-2); }}
.who a {{ color: var(--t20i); text-decoration: none; border-bottom: 1px solid currentColor; }}
.who a:hover {{ color: var(--ink); }}

/* quiet stat strip */
.strip {{ display: flex; flex-wrap: wrap; gap: 0.4rem 2.6rem; padding: 0.9rem 0 1.1rem;
  border-top: 1px solid var(--rule); border-bottom: 1px solid var(--rule); margin: 0.4rem 0 1.2rem; }}
.strip div {{ min-width: 7rem; }}
.strip b {{ display: block; font-family: {DISPLAY}; font-weight: 800; font-size: 2.4rem; line-height: 1;
  font-variant-numeric: tabular-nums; }}
.strip span {{ font-size: 0.9rem; color: var(--ink-2); }}

/* key next to a chart */
.key {{ display: inline-flex; align-items: center; gap: 0.45rem; margin-right: 1.2rem; font-size: 0.92rem;
  color: var(--ink-2); }}
.key i {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; }}

/* widgets */
.stButton button, [data-testid="stPageLink"] a {{ transition: transform 140ms var(--ease-out); }}
.stButton button:active, [data-testid="stPageLink"] a:active {{ transform: scale(0.97); }}
[data-testid="stPageLink"] a span, [data-testid="stPageLink"] a p {{ color: var(--t20i) !important; font-weight: 600; }}
[data-baseweb="tab-list"] {{ gap: 1.4rem; border-bottom: 1px solid var(--rule); }}
[data-baseweb="tab"] p {{ font-weight: 600; font-size: 1rem; }}
[data-testid="stDataFrame"] {{ border-top: 1px solid var(--rule); }}
:focus-visible {{ outline: 2px solid var(--t20i) !important; outline-offset: 2px; }}
</style>
"""


def apply() -> None:
    st.html(CSS)


# --------------------------------------------------------------------------- Plotly

pio.templates["ground"] = go.layout.Template(layout=dict(
    font=dict(family="Instrument Sans, system-ui, sans-serif", color=INK, size=13),
    paper_bgcolor=CHALK, plot_bgcolor=CHALK,
    colorway=[T20I, PSL, PAK, OTHER],
    xaxis=dict(gridcolor=RULE, zeroline=False, linecolor=RULE, ticks="", title_font=dict(color=INK_2),
               tickfont=dict(color=INK_3)),
    yaxis=dict(gridcolor=RULE, zeroline=False, linecolor=RULE, ticks="", title_font=dict(color=INK_2),
               tickfont=dict(color=INK_3)),
    hoverlabel=dict(bgcolor=INK, bordercolor=INK, font=dict(color=CHALK, family="Instrument Sans")),
    margin=dict(l=10, r=10, t=20, b=10),
    legend=dict(orientation="h", y=1.04, x=0, yanchor="bottom", title_text="", font=dict(color=INK_2)),
))
pio.templates.default = "ground"


def chart(fig, height=440):
    fig.update_layout(height=height)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


# --------------------------------------------------------------------------- HTML blocks

def lede(text: str) -> None:
    st.html(f'<p class="lede">{text}</p>')


def note(text: str) -> None:
    st.html(f'<p class="note">{text}</p>')


def strip(items: list[tuple[str, str]]) -> None:
    cells = "".join(f"<div><b>{escape(v)}</b><span>{escape(k)}</span></div>" for k, v in items)
    st.html(f'<div class="strip">{cells}</div>')


def key(items: list[tuple[str, str]]) -> None:
    st.html("".join(f'<span class="key"><i style="background:{c}"></i>{escape(t)}</span>' for t, c in items))
