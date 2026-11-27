"""Parse every raw match file and (re)load the raw.* tables in data/cricket.duckdb.

Tables are created with explicit column types, so a column that happens to be all-null
(or a table with no rows, e.g. parse_issues) still gets the right schema.

Run from the repo root:  python load/load_duckdb.py
"""
import pathlib
import sys
import time

import duckdb
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from parse import TABLES, parse_match  # noqa: E402

RAW_DIR = pathlib.Path("data/raw")
DB_PATH = pathlib.Path("data/cricket.duckdb")
REGISTER_PATH = pathlib.Path("data/register/people.csv")
COMPS = ["psl", "t20i"]

SCHEMA = {
    "matches": {
        "match_id": "VARCHAR", "competition": "VARCHAR", "source_file": "VARCHAR",
        "data_version": "VARCHAR", "revision": "INTEGER", "match_date": "DATE",
        "n_dates": "INTEGER", "season": "VARCHAR", "venue_raw": "VARCHAR", "city": "VARCHAR",
        "gender": "VARCHAR", "team_type": "VARCHAR", "match_type": "VARCHAR",
        "match_type_number": "INTEGER", "balls_per_over": "INTEGER", "scheduled_overs": "INTEGER",
        "event_name": "VARCHAR", "event_stage": "VARCHAR", "event_group": "VARCHAR",
        "match_number": "INTEGER", "team1_raw": "VARCHAR", "team2_raw": "VARCHAR",
        "toss_winner": "VARCHAR", "toss_decision": "VARCHAR", "winner": "VARCHAR",
        "win_by_runs": "INTEGER", "win_by_wickets": "INTEGER", "win_by_innings": "INTEGER",
        "result": "VARCHAR", "method": "VARCHAR", "super_over_winner": "VARCHAR",
        "bowl_out_winner": "VARCHAR", "player_of_match": "VARCHAR", "missing_info": "VARCHAR",
        "supersubs": "VARCHAR", "n_innings": "INTEGER",
    },
    "match_players": {
        "match_id": "VARCHAR", "team_raw": "VARCHAR", "list_order": "INTEGER",
        "player_id": "VARCHAR", "player_name": "VARCHAR",
    },
    "innings": {
        "match_id": "VARCHAR", "innings": "INTEGER", "batting_team_raw": "VARCHAR",
        "is_super_over": "BOOLEAN", "target_runs": "INTEGER", "target_overs": "DOUBLE",
        "target_balls": "INTEGER", "penalty_pre": "INTEGER", "penalty_post": "INTEGER",
        "miscounted_overs": "VARCHAR", "absent_hurt": "VARCHAR",
    },
    "powerplays": {
        "match_id": "VARCHAR", "innings": "INTEGER", "pp_from": "DOUBLE", "pp_to": "DOUBLE",
        "pp_type": "VARCHAR",
    },
    "deliveries": {
        "match_id": "VARCHAR", "innings": "INTEGER", "delivery_seq": "INTEGER",
        "over": "INTEGER", "delivery_in_over": "INTEGER", "legal_ball_in_over": "INTEGER",
        "batter_id": "VARCHAR", "non_striker_id": "VARCHAR", "bowler_id": "VARCHAR",
        "batter": "VARCHAR", "non_striker": "VARCHAR", "bowler": "VARCHAR",
        "runs_batter": "INTEGER", "runs_extras": "INTEGER", "runs_total": "INTEGER",
        "non_boundary": "BOOLEAN", "wides": "INTEGER", "noballs": "INTEGER",
        "byes": "INTEGER", "legbyes": "INTEGER", "penalty": "INTEGER", "has_review": "BOOLEAN",
    },
    "wickets": {
        "match_id": "VARCHAR", "innings": "INTEGER", "delivery_seq": "INTEGER",
        "wicket_no_on_ball": "INTEGER", "kind": "VARCHAR", "player_out_id": "VARCHAR",
        "player_out": "VARCHAR", "bowler_id": "VARCHAR",
    },
    "fielders": {
        "match_id": "VARCHAR", "innings": "INTEGER", "delivery_seq": "INTEGER",
        "wicket_no_on_ball": "INTEGER", "kind": "VARCHAR", "fielder_name": "VARCHAR",
        "fielder_id": "VARCHAR", "is_substitute": "BOOLEAN",
    },
    "replacements": {
        "match_id": "VARCHAR", "innings": "INTEGER", "delivery_seq": "INTEGER",
        "rep_type": "VARCHAR", "player_in": "VARCHAR", "player_in_id": "VARCHAR",
        "player_out": "VARCHAR", "player_out_id": "VARCHAR", "team_raw": "VARCHAR",
        "reason": "VARCHAR", "role": "VARCHAR",
    },
    "parse_issues": {"match_id": "VARCHAR", "issue": "VARCHAR", "detail": "VARCHAR"},
}
assert set(SCHEMA) == set(TABLES)


def parse_all() -> dict:
    acc = {t: [] for t in TABLES}
    for comp in COMPS:
        for path in sorted((RAW_DIR / comp).glob("*.json")):
            try:
                parsed = parse_match(path, comp)
                for t in TABLES:
                    acc[t].extend(parsed[t])
            except Exception as e:                                       # E49
                acc["parse_issues"].append({"match_id": f"{comp}_{path.stem}",
                                            "issue": "parse_failed", "detail": repr(e)})
    return acc


def main(db_path: pathlib.Path = DB_PATH) -> None:
    t0 = time.time()
    acc = parse_all()
    print(f"parsed in {time.time() - t0:.1f}s")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    for t in TABLES:
        cols = SCHEMA[t]
        df = pd.DataFrame(acc[t], columns=list(cols)).astype(object)
        df = df.where(df.notna(), None)
        col_defs = ", ".join(f'"{c}" {typ}' for c, typ in cols.items())
        con.execute(f"CREATE OR REPLACE TABLE raw.{t} ({col_defs})")
        if len(df):
            con.register("df", df)
            select = ", ".join(f'CAST("{c}" AS {typ})' for c, typ in cols.items())
            con.execute(f"INSERT INTO raw.{t} SELECT {select} FROM df")
            con.unregister("df")
        n = con.execute(f"SELECT count(*) FROM raw.{t}").fetchone()[0]
        print(f"raw.{t:15s} {n:>10,} rows")

    # Cricsheet people register: player ID -> unique name + cross-reference IDs (Cricinfo etc.)
    if REGISTER_PATH.exists():
        con.execute("CREATE OR REPLACE TABLE raw.people AS "
                    "SELECT * FROM read_csv(?, header = true, all_varchar = true)",
                    [str(REGISTER_PATH)])
        n = con.execute("SELECT count(*) FROM raw.people").fetchone()[0]
        print(f"raw.{'people':15s} {n:>10,} rows")
    else:
        print("raw.people skipped: run extract/download.py first")
    con.close()
    print(f"done in {time.time() - t0:.1f}s -> {db_path}")


if __name__ == "__main__":
    main()
