"""PSL to international: does form translate?   Run: streamlit run dashboard/app.py"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

import data  # noqa: E402
import theme  # noqa: E402

st.set_page_config(page_title="PSL to International", page_icon="🏏", layout="wide",
                   initial_sidebar_state="collapsed")
theme.apply()

if not data.ready():
    st.title("No data yet")
    theme.lede("The warehouse hasn't been built. Run <b>python flows/pipeline.py</b> from the project folder "
               "(about 10 minutes the first time), then refresh this page.")
    st.stop()

V = Path(__file__).resolve().parent / "views"
pages = [
    st.Page(V / "headlines.py", title="Findings", default=True),
    st.Page(V / "exchange_rate.py", title="Exchange rate", url_path="exchange-rate"),
    st.Page(V / "player.py", title="Players", url_path="players"),
    st.Page(V / "translation.py", title="What carries over", url_path="what-carries-over"),
    st.Page(V / "report_card.py", title="Selector report card", url_path="report-card"),
    st.Page(V / "data_quality.py", title="Data quality", url_path="data-quality"),
]
st.navigation(pages, position="top").run()
