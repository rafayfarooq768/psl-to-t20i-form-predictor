"""Week 1 - Edge-case hunt.

Scans every raw match file and lists real examples of the edge cases in PLAN.md section 7,
plus the distinct values of gender / match_type / team_type per competition (E48, M10).
Writes docs/edge_case_examples.md.

Run from the repo root:  python extract/hunt_edge_cases.py
"""
import collections
import sys
import json
import pathlib

RAW_DIR = pathlib.Path("data/raw")
OUT = pathlib.Path("docs/edge_case_examples.md")
COMPS = ["psl", "t20i"]

# hit key -> PLAN.md edge-case id
EDGE_IDS = {
    "wide": "E1", "noball": "E2", "wide_5plus": "E3", "byes_off_noball": "E4",
    "penalty_in_play": "E5", "innings_penalty": "E6", "non_boundary": "E7",
    "bat_runs_5_or_7": "E8", "stumped_off_wide": "E9", "run_out_off_extra": "E10",
    "non_striker_out": "E11", "multi_wicket_ball": "E12", "kind:retired hurt": "",
    "retired_hurt_then_returned": "E13", "kind:retired out": "E14", "kind:timed out": "E15",
    "kind:handled the ball": "E16", "kind:hit the ball twice": "E16",
    "kind:obstructing the field": "E16", "non_striker_only": "E17",
    "mid_over_bowler_change": "E19", "role_replacement": "E20", "miscounted_overs": "E21",
    "match_replacement": "E22", "sub_fielder": "E23", "run_out_no_fielder": "E24",
    "kind:caught and bowled": "E25", "super_over_innings": "E26", "multiple_super_overs": "E27",
    "bowl_out": "E28", "no_result_after_play": "E29", "abandoned_no_ball": "E30",
    "method:Awarded": "E31", "method:D/L": "E32", "method:VJD": "E32",
    "reduced_target": "E33", "info_missing": "E34", "name_not_in_registry": "E37",
    "malformed_json": "E49",
}


def scan(path: pathlib.Path, hits: dict, types: collections.Counter, comp: str) -> None:
    m = json.loads(path.read_text(encoding="utf-8"))
    info = m["info"]
    name = path.name
    reg = info.get("registry", {}).get("people", {})
    types[(comp, info.get("gender"), info.get("match_type"), info.get("team_type"))] += 1

    o = info.get("outcome", {})
    if o.get("method"):
        hits[f"method:{o['method']}"].add(name)
    if o.get("result"):
        hits[f"result:{o['result']}"].add(name)
    if o.get("eliminator"):
        hits["super_over_decided"].add(name)
    if o.get("bowl_out"):
        hits["bowl_out"].add(name)
    if info.get("missing"):
        hits["info_missing"].add(name)

    innings = m.get("innings", [])
    if not innings:
        hits["abandoned_no_ball"].add(name)
    elif o.get("result") == "no result":
        hits["no_result_after_play"].add(name)
    if sum(1 for i in innings if i.get("super_over")) > 2:     # one super over = 2 innings
        hits["multiple_super_overs"].add(name)

    sched_balls = (info.get("overs") or 20) * info.get("balls_per_over", 6)
    for inn in innings:
        if inn.get("super_over"):
            hits["super_over_innings"].add(name)
        if inn.get("miscounted_overs"):
            hits["miscounted_overs"].add(name)
        if inn.get("penalty_runs"):
            hits["innings_penalty"].add(name)
        t = inn.get("target", {})
        if t.get("overs") is not None and not inn.get("super_over"):
            ov = t["overs"]
            if int(ov) * 6 + round((ov - int(ov)) * 10) < sched_balls:
                hits["reduced_target"].add(name)

        strikers, non_strikers, retired_hurt = set(), set(), set()
        for over in inn.get("overs", []):
            if len({d["bowler"] for d in over["deliveries"]}) > 1:
                hits["mid_over_bowler_change"].add(name)
            for d in over["deliveries"]:
                ex, runs = d.get("extras", {}), d["runs"]
                for p in (d["batter"], d["non_striker"], d["bowler"]):
                    if p not in reg:
                        hits["name_not_in_registry"].add(name)
                if d["batter"] in retired_hurt or d["non_striker"] in retired_hurt:
                    hits["retired_hurt_then_returned"].add(name)
                strikers.add(d["batter"])
                non_strikers.add(d["non_striker"])
                if "wides" in ex:
                    hits["wide"].add(name)
                    if ex["wides"] >= 5:
                        hits["wide_5plus"].add(name)
                if "noballs" in ex:
                    hits["noball"].add(name)
                    if "byes" in ex or "legbyes" in ex:
                        hits["byes_off_noball"].add(name)
                if "penalty" in ex:
                    hits["penalty_in_play"].add(name)
                if runs.get("non_boundary"):
                    hits["non_boundary"].add(name)
                if runs["batter"] in (5, 7):
                    hits["bat_runs_5_or_7"].add(name)
                reps = d.get("replacements", {})
                if reps.get("match"):
                    hits["match_replacement"].add(name)
                if reps.get("role"):
                    hits["role_replacement"].add(name)
                ws = d.get("wickets", [])
                if len(ws) > 1:
                    hits["multi_wicket_ball"].add(name)
                for w in ws:
                    kind = w["kind"]
                    hits[f"kind:{kind}"].add(name)
                    if kind == "retired hurt":
                        retired_hurt.add(w["player_out"])
                    if w["player_out"] == d["non_striker"]:
                        hits["non_striker_out"].add(name)
                    if "wides" in ex:
                        hits["wicket_off_wide"].add(name)
                        if kind == "stumped":
                            hits["stumped_off_wide"].add(name)
                    if kind == "run out" and ("wides" in ex or "noballs" in ex):
                        hits["run_out_off_extra"].add(name)
                    if kind == "run out" and not w.get("fielders"):
                        hits["run_out_no_fielder"].add(name)
                    for f in w.get("fielders", []):
                        if f.get("substitute"):
                            hits["sub_fielder"].add(name)
        if non_strikers - strikers:
            hits["non_striker_only"].add(name)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    hits = collections.defaultdict(set)
    types = collections.Counter()
    counts = {}
    for comp in COMPS:
        files = sorted((RAW_DIR / comp).glob("*.json"))
        counts[comp] = len(files)
        for p in files:
            try:
                scan(p, hits, types, comp)
            except Exception as e:                       # E49
                hits["malformed_json"].add(f"{p.name} ({e!r})")

    lines = ["# Edge cases found in the real data", "",
             "Generated by `extract/hunt_edge_cases.py`. Counts are distinct match files.", "",
             "## Files per competition", "", "| Competition | Files |", "|---|---|"]
    lines += [f"| {c} | {n:,} |" for c, n in counts.items()]
    lines += ["", "## gender / match_type / team_type (E48, M10)", "",
              "| Comp | gender | match_type | team_type | Files |", "|---|---|---|---|---|"]
    lines += [f"| {c} | {g} | {mt} | {tt} | {n:,} |" for (c, g, mt, tt), n in sorted(types.items())]
    lines += ["", "## Edge cases", "", "| Edge case | Plan ID | Files | Examples |", "|---|---|---|---|"]
    for k in sorted(hits):
        ex = ", ".join(f"`{x}`" for x in sorted(hits[k])[:3])
        lines.append(f"| {k} | {EDGE_IDS.get(k, '')} | {len(hits[k]):,} | {ex} |")
    missing = sorted({v for v in EDGE_IDS.values()} - {EDGE_IDS[k] for k in hits if k in EDGE_IDS})
    lines += ["", f"**Searched for but not found:** {', '.join(missing) or 'none'}", ""]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
