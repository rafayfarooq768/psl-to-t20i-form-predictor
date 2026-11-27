"""Sanity checks on the raw.* tables, plus scorecards to compare by hand with ESPNcricinfo.

Run from the repo root:
    python load/validate.py                      # checks + default scorecards
    python load/validate.py t20i_1234567 ...     # checks + scorecards for chosen matches

Cricsheet file names are ESPNcricinfo match IDs, so each scorecard prints a Cricinfo link.
"""
import sys

import duckdb

DB_PATH = "data/cricket.duckdb"

# name -> SQL returning offending rows (0 rows = pass)
CHECKS = {
    "runs.total = batter + extras (R1)":
        "select * from raw.deliveries where runs_total <> runs_batter + runs_extras",
    "extras = wides+noballs+byes+legbyes+penalty (R2)":
        "select * from raw.deliveries where runs_extras <> wides + noballs + byes + legbyes + penalty",
    "every delivery has batter/non-striker/bowler IDs":
        "select * from raw.deliveries where batter_id is null or non_striker_id is null or bowler_id is null",
    "every dismissed player has an ID":
        "select * from raw.wickets where player_out_id is null",
    "no duplicate delivery keys":
        "select match_id, innings, delivery_seq from raw.deliveries group by all having count(*) > 1",
    "gender/team_type/match_type as expected (M10)":
        """select * from raw.matches where gender <> 'male' or match_type <> 'T20'
           or team_type <> case competition when 'psl' then 'club' else 'international' end""",
    "at most 2 regular innings per match":
        "select match_id from raw.innings where not is_super_over group by 1 having count(*) > 2",
    "regular innings without deliveries (info)":
        """select i.match_id, i.innings from raw.innings i
           left join (select distinct match_id, innings from raw.deliveries) d using (match_id, innings)
           where d.match_id is null and not i.is_super_over""",
}

INFO = {
    "matches per competition":
        "select competition, count(*) matches, min(match_date) first, max(match_date) last "
        "from raw.matches group by 1 order by 1",
    "players listed per team (should be 11; more = substitutes listed)":
        "select n_players, count(*) teams from (select match_id, team_raw, count(*) n_players "
        "from raw.match_players group by all) group by 1 order by 1",
    "replacement reasons":
        "select rep_type, reason, count(*) n from raw.replacements group by all order by n desc",
    "won-by-runs margin mismatches (non-D/L, excl. penalty runs) - investigate":
        """with t as (select d.match_id, d.innings, sum(runs_total) r from raw.deliveries d
                      join raw.innings i using (match_id, innings) where not i.is_super_over group by all),
           p as (select match_id, max(case when innings = 1 then r end) inn1,
                        max(case when innings = 2 then r end) inn2 from t group by 1)
           select m.match_id, m.winner, m.win_by_runs, p.inn1, p.inn2 from raw.matches m join p using (match_id)
           where m.win_by_runs is not null and m.method is null and p.inn1 - p.inn2 <> m.win_by_runs""",
}


def pick_default_matches(con) -> list[str]:
    q = {
        "latest PSL final": "select match_id from raw.matches where competition = 'psl' "
                            "and event_stage ilike '%final%' order by match_date desc limit 1",
        "latest Pakistan T20I": "select match_id from raw.matches where competition = 't20i' "
                                "and 'Pakistan' in (team1_raw, team2_raw) and result is null "
                                "order by match_date desc limit 1",
        "latest D/L PSL match": "select match_id from raw.matches where competition = 'psl' "
                                "and method = 'D/L' order by match_date desc limit 1",
    }
    ids = []
    for label, sql in q.items():
        row = con.execute(sql).fetchone()
        if row:
            ids.append(row[0])
    return ids


def scorecard(con, match_id: str) -> None:
    m = con.execute("""select competition, match_date, team1_raw, team2_raw, venue_raw, event_name,
                              event_stage, winner, win_by_runs, win_by_wickets, method, result, source_file
                       from raw.matches where match_id = ?""", [match_id]).fetchone()
    if not m:
        print(f"\n{match_id}: not found")
        return
    comp, date, t1, t2, venue, event, stage, winner, by_r, by_w, method, result, src = m
    margin = f"{by_r} runs" if by_r else f"{by_w} wickets" if by_w else result or ""
    print(f"\n=== {t1} vs {t2} | {date} | {event} {stage or ''} | {venue}")
    print(f"    result: {winner or ''} {margin} {('(' + method + ')') if method else ''}")
    print(f"    Cricinfo: https://www.espncricinfo.com/matches/engine/match/{src.removesuffix('.json')}.html")

    innings = con.execute("""
        select i.innings, i.batting_team_raw, i.is_super_over, i.penalty_pre + i.penalty_post,
               sum(d.runs_total), sum(case when d.wides = 0 and d.noballs = 0 then 1 else 0 end)
        from raw.innings i join raw.deliveries d using (match_id, innings)
        where i.match_id = ? group by all order by 1""", [match_id]).fetchall()
    for inn, team, so, pen, runs, legal in innings:
        wk = con.execute("""select count(*) from raw.wickets where match_id = ? and innings = ?
                            and kind not in ('retired hurt', 'retired not out')""",
                         [match_id, inn]).fetchone()[0]
        top = con.execute("""
            select d.batter, sum(runs_batter), sum(case when wides = 0 then 1 else 0 end),
                   max(case when w.player_out_id = d.batter_id then 1 else 0 end)
            from raw.deliveries d
            left join raw.wickets w on w.match_id = d.match_id and w.innings = d.innings
                 and w.player_out_id = d.batter_id
                 and w.kind not in ('retired hurt', 'retired not out')
            where d.match_id = ? and d.innings = ?
            group by d.batter order by 2 desc, 3 limit 1""", [match_id, inn]).fetchone()
        best = con.execute("""
            select bowler, sum(wk), sum(rc), sum(lb) from (
                select d.bowler, d.runs_batter + d.wides + d.noballs rc,
                       case when d.wides = 0 and d.noballs = 0 then 1 else 0 end lb,
                       (select count(*) from raw.wickets w where w.match_id = d.match_id
                          and w.innings = d.innings and w.delivery_seq = d.delivery_seq
                          and w.kind in ('bowled','caught','caught and bowled','lbw','stumped','hit wicket')) wk
                from raw.deliveries d where d.match_id = ? and d.innings = ?)
            group by bowler order by 2 desc, 3 limit 1""", [match_id, inn]).fetchone()
        label = "super over" if so else f"innings {inn}"
        star = "" if top[3] else "*"
        print(f"    {label:10s} {team:28s} {runs + pen}/{wk} ({legal // 6}.{legal % 6} ov)"
              f" | top: {top[0]} {top[1]}{star} ({top[2]}b)"
              f" | best bowling: {best[0]} {best[1]}/{best[2]} ({best[3] // 6}.{best[3] % 6} ov)")


def main(match_ids: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")          # player names with accents on Windows
    con = duckdb.connect(DB_PATH, read_only=True)
    failures = 0
    print("CHECKS")
    for name, sql in CHECKS.items():
        n = con.execute(f"select count(*) from ({sql})").fetchone()[0]
        status = "PASS" if n == 0 else ("INFO" if "(info)" in name else "FAIL")
        failures += status == "FAIL"
        print(f"  [{status}] {name}: {n:,} rows")
    for name, sql in INFO.items():
        print(f"\n{name}")
        print(con.execute(sql).df().to_string(index=False))

    print("\nSCORECARDS (compare with Cricinfo)")
    for mid in match_ids or pick_default_matches(con):
        scorecard(con, mid)
    con.close()
    return failures


if __name__ == "__main__":
    sys.exit(1 if main(sys.argv[1:]) else 0)
