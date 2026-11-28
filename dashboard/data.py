"""Read-only access to the warehouse and the insight outputs, cached."""
import json
import re
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "cricket.duckdb"
INSIGHTS = ROOT / "docs" / "insights"
RUN_RESULTS = ROOT / "dbt_cricket" / "target" / "run_results.json"
REPO = "https://github.com/rafayfarooq768/psl-to-t20i-form-predictor"


def ready() -> bool:
    return DB.exists()


@st.cache_resource
def _con():
    return duckdb.connect(str(DB), read_only=True)


@st.cache_data(ttl=3600, show_spinner=False)
def q(sql: str, params: tuple = ()) -> pd.DataFrame:
    return _con().cursor().execute(sql, list(params)).df()


@st.cache_data(ttl=3600, show_spinner=False)
def csv(name: str) -> pd.DataFrame:
    return pd.read_csv(INSIGHTS / "data" / f"{name}.csv")


@st.cache_data(ttl=3600, show_spinner=False)
def as_of() -> str:
    d = q("select max(match_dt) as d from staging.stg_matches").d.iloc[0]
    return f"{d.day} {d:%b %Y}"


@st.cache_data(ttl=3600, show_spinner=False)
def counts() -> dict:
    r = q("""
        select count(distinct match_id) filter (where competition = 'psl')  as psl,
               count(distinct match_id) filter (where competition = 't20i') as t20i,
               count(*) as deliveries
        from staging.stg_deliveries d join staging.stg_matches m using (match_id)""").iloc[0]
    return {k: int(v) for k, v in r.items()}


@st.cache_data(ttl=3600, show_spinner=False)
def test_results() -> pd.DataFrame | None:
    if not RUN_RESULTS.exists():
        return None
    r = json.loads(RUN_RESULTS.read_text(encoding="utf-8"))
    rows = []
    for x in r["results"]:
        uid = x["unique_id"]
        kind = uid.split(".")[0]
        if kind not in ("test", "unit_test"):
            continue
        name = uid.split(".")[2] if kind == "test" else uid.split(".")[-1]
        rows.append({"test": name, "status": x["status"], "kind": "unit test" if kind == "unit_test" else (
            "rule check" if name.startswith("assert_") else "schema test"),
                     "failures": x.get("failures") or 0})
    df = pd.DataFrame(rows)
    df.attrs["generated_at"] = r["metadata"]["generated_at"][:10]
    return df


def md_table(path: Path, after: str | None = None) -> pd.DataFrame:
    """First markdown table in a file (optionally after a heading containing `after`)."""
    text = path.read_text(encoding="utf-8")
    if after and after in text:
        text = text[text.index(after):]
    lines, started = [], False
    for line in text.splitlines():
        if line.startswith("|"):
            started = True
            lines.append(line)
        elif started:
            break
    if len(lines) < 3:
        return pd.DataFrame()
    split = lambda l: [c.strip() for c in l.strip().strip("|").split("|")]
    df = pd.DataFrame([split(l) for l in lines[2:]], columns=split(lines[0]))
    return df.replace({r"\*\*(.*?)\*\*": r"\1", r"`(.*?)`": r"\1", r"\[(.*?)\]\(.*?\)": r"\1"}, regex=True)


@st.cache_data(ttl=3600, show_spinner=False)
def golden_record() -> pd.DataFrame:
    df = md_table(ROOT / "docs" / "golden_record.md", after="| Player | Comp |")
    if not df.empty:
        df = df.replace("", pd.NA)
        df[["Player", "Comp"]] = df[["Player", "Comp"]].ffill()
        df = df.fillna("")
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def edge_cases() -> pd.DataFrame:
    text = (ROOT / "PLAN.md").read_text(encoding="utf-8")
    rows = [l for l in text.splitlines() if re.match(r"^\| E\d+ \|", l)]
    split = lambda l: [c.strip() for c in l.strip().strip("|").split("|")]
    df = pd.DataFrame([split(l)[:3] for l in rows], columns=["id", "case", "how it shows in the data"])
    df["n"] = df.id.str[1:].astype(int)
    df = df.drop_duplicates("id").sort_values("n").drop(columns="n")
    return df.replace({r"\*\*(.*?)\*\*": r"\1", r"`(.*?)`": r"\1"}, regex=True)
