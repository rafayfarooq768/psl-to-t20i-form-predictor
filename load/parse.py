"""Parse one Cricsheet match JSON into flat rows for 9 raw tables.

Nothing is filtered or "fixed" here: raw stays raw. Super overs are kept with a flag,
every wicket on a ball is kept, and problems are logged to parse_issues instead of raising.
Cricket rules are applied later, in dbt.
"""
import json
import pathlib

TABLES = ["matches", "match_players", "innings", "powerplays", "deliveries",
          "wickets", "fielders", "replacements", "parse_issues"]


def overs_to_balls(overs, bpo=6):
    """Cricket notation, not decimal: 35.1 overs -> 211 balls (rule B7)."""
    if overs is None:
        return None
    whole = int(overs)
    part = round((overs - whole) * 10)
    return whole * bpo + part


def parse_match(path: pathlib.Path, comp: str) -> dict:
    m = json.loads(path.read_text(encoding="utf-8"))
    info = m["info"]
    match_id = f"{comp}_{path.stem}"
    reg = info.get("registry", {}).get("people", {})
    out = {t: [] for t in TABLES}
    logged = set()

    def issue(kind, detail):
        out["parse_issues"].append({"match_id": match_id, "issue": kind, "detail": detail})

    def pid(name):
        if name is None:
            return None
        if name not in reg and name not in logged:          # E37, once per match + name
            logged.add(name)
            issue("name_not_in_registry", name)
        return reg.get(name)

    outcome, event, toss = info.get("outcome", {}), info.get("event", {}), info.get("toss", {})
    by = outcome.get("by", {})
    bpo = info.get("balls_per_over", 6)
    innings_list = m.get("innings", [])
    teams = info.get("teams", [])
    if len(teams) != 2:
        issue("unexpected_team_count", json.dumps(teams))
        teams = (teams + [None, None])[:2]

    out["matches"].append({
        "match_id": match_id, "competition": comp, "source_file": path.name,
        "data_version": m.get("meta", {}).get("data_version"),
        "revision": m.get("meta", {}).get("revision"),
        "match_date": info["dates"][0], "n_dates": len(info["dates"]),
        "season": str(info.get("season")),
        "venue_raw": info.get("venue"), "city": info.get("city"),
        "gender": info.get("gender"), "team_type": info.get("team_type"),
        "match_type": info.get("match_type"),
        "match_type_number": info.get("match_type_number"),
        "balls_per_over": bpo, "scheduled_overs": info.get("overs"),
        "event_name": event.get("name"), "event_stage": event.get("stage"),
        "event_group": None if event.get("group") is None else str(event.get("group")),
        "match_number": event.get("match_number"),
        "team1_raw": teams[0], "team2_raw": teams[1],
        "toss_winner": toss.get("winner"), "toss_decision": toss.get("decision"),
        "winner": outcome.get("winner"),
        "win_by_runs": by.get("runs"), "win_by_wickets": by.get("wickets"),
        "win_by_innings": by.get("innings"),
        "result": outcome.get("result"), "method": outcome.get("method"),
        "super_over_winner": outcome.get("eliminator"),
        "bowl_out_winner": outcome.get("bowl_out"),
        "player_of_match": ",".join(info.get("player_of_match", [])),
        "missing_info": json.dumps(info.get("missing", [])),
        "supersubs": json.dumps(info.get("supersubs", {})),
        "n_innings": len(innings_list),
    })

    for team, names in info.get("players", {}).items():
        for order, name in enumerate(names, start=1):
            out["match_players"].append({"match_id": match_id, "team_raw": team,
                                         "list_order": order,
                                         "player_id": pid(name), "player_name": name})

    for inn_no, inn in enumerate(innings_list, start=1):
        target, pen = inn.get("target", {}), inn.get("penalty_runs", {})
        out["innings"].append({
            "match_id": match_id, "innings": inn_no, "batting_team_raw": inn["team"],
            "is_super_over": bool(inn.get("super_over", False)),
            "target_runs": target.get("runs"),
            "target_overs": target.get("overs"),
            "target_balls": overs_to_balls(target.get("overs"), bpo),
            "penalty_pre": pen.get("pre", 0), "penalty_post": pen.get("post", 0),
            "miscounted_overs": json.dumps(inn.get("miscounted_overs", {})),
            "absent_hurt": ",".join(inn.get("absent_hurt", [])),
        })
        for pp in inn.get("powerplays", []):
            out["powerplays"].append({"match_id": match_id, "innings": inn_no,
                                      "pp_from": pp["from"], "pp_to": pp["to"],
                                      "pp_type": pp.get("type")})

        seq = 0
        for over in inn.get("overs", []):
            legal_in_over = 0
            for i, d in enumerate(over["deliveries"], start=1):
                seq += 1
                ex, runs = d.get("extras", {}), d["runs"]
                is_legal = ex.get("wides", 0) == 0 and ex.get("noballs", 0) == 0
                if is_legal:
                    legal_in_over += 1
                base = {"match_id": match_id, "innings": inn_no, "delivery_seq": seq}
                bowler_id = pid(d["bowler"])
                out["deliveries"].append({
                    **base,
                    "over": over["over"], "delivery_in_over": i,
                    "legal_ball_in_over": legal_in_over if is_legal else None,
                    "batter_id": pid(d["batter"]), "non_striker_id": pid(d["non_striker"]),
                    "bowler_id": bowler_id,
                    "batter": d["batter"], "non_striker": d["non_striker"], "bowler": d["bowler"],
                    "runs_batter": runs["batter"], "runs_extras": runs["extras"],
                    "runs_total": runs["total"],
                    "non_boundary": bool(runs.get("non_boundary", False)),
                    "wides": ex.get("wides", 0), "noballs": ex.get("noballs", 0),
                    "byes": ex.get("byes", 0), "legbyes": ex.get("legbyes", 0),
                    "penalty": ex.get("penalty", 0),
                    "has_review": "review" in d,
                })
                for w_no, w in enumerate(d.get("wickets", []), start=1):      # ALL wickets (E12)
                    out["wickets"].append({**base, "wicket_no_on_ball": w_no, "kind": w["kind"],
                                           "player_out_id": pid(w["player_out"]),
                                           "player_out": w["player_out"],
                                           "bowler_id": bowler_id})
                    for f in w.get("fielders", []):
                        name = f.get("name")
                        out["fielders"].append({**base, "wicket_no_on_ball": w_no,
                                                "kind": w["kind"], "fielder_name": name,
                                                "fielder_id": reg.get(name),  # subs may be unregistered
                                                "is_substitute": bool(f.get("substitute", False))})
                reps = d.get("replacements", {})
                for rep_type in ("match", "role"):
                    for r in reps.get(rep_type, []):
                        out["replacements"].append({
                            **base, "rep_type": rep_type,
                            "player_in": r.get("in"), "player_in_id": reg.get(r.get("in")),
                            "player_out": r.get("out"), "player_out_id": reg.get(r.get("out")),
                            "team_raw": r.get("team"), "reason": r.get("reason"),
                            "role": r.get("role")})
    return out
