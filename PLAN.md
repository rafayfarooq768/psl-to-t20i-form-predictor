# PSL → International Form Predictor

**An end-to-end ETL and analytics project:** Does performing well in the Pakistan Super League (PSL) predict performing well in T20 internationals?

- **Stack:** Python · DuckDB · dbt (dbt-duckdb) · Prefect · Streamlit · Docker
- **Duration:** ~6 weeks (part-time)
- **Data:** Cricsheet ball-by-ball JSON (free, JSON format v1.2.x)

> **In plain words:** download every ball of every PSL and T20 international match, clean it using cricket's real scoring rules, store it in a small database, then find out whether PSL stars are also international stars. Finally, show the results on a website.

---

## Table of Contents

1. [Research Questions](#1-research-questions)
2. [Data Sources](#2-data-sources)
3. [Architecture](#3-architecture)
4. [Repo Structure](#4-repo-structure)
5. [Setup](#5-setup)
6. [The Cricket Rulebook](#6-the-cricket-rulebook-every-rule-the-pipeline-must-encode)
7. [Edge Case Catalogue](#7-edge-case-catalogue)
8. [Week 1 — Extract](#week-1--extract)
9. [Week 2 — Parse & Load](#week-2--parse--load)
10. [Week 3 — dbt Core Models](#week-3--dbt-core-models)
11. [Week 4 — Edge Cases, Tests & Reconciliation](#week-4--edge-cases-tests--reconciliation)
12. [Week 5 — Insights That Impress](#week-5--insights-that-impress)
13. [Week 6 — Orchestration, Dashboard & Ship](#week-6--orchestration-dashboard--ship)
14. [Stretch Goals](#14-stretch-goals)
15. [Presenting the Project](#15-presenting-the-project)
16. [Master Checklist](#16-master-checklist)

---

## 1. Research Questions

**Main question:** Does PSL performance predict T20I performance?

Sub-questions:

- What is the **"PSL exchange rate"**: how much do a player's numbers change when they move to internationals?
- Which stats **actually translate** (strike rate, boundary %, dot %, average, economy), and which are noise?
- How many balls does it take before a player's PSL strike rate **means anything**?
- Who are the **over-performers** and **under-performers** relative to their PSL numbers?
- Do Pakistani batters change tempo between the PSL and internationals more or less than overseas players do?
- How much do T20I numbers get **inflated by weak opposition**?
- Does PSL **death-over** and **pressure** performance translate?

---

## 2. Data Sources

| Data | URL | Notes |
|---|---|---|
| PSL (men) | `https://cricsheet.org/downloads/psl_male_json.zip` | Grows each season; real count recorded in `docs/edge_case_examples.md` |
| T20Is (men) | `https://cricsheet.org/downloads/t20s_male_json.zip` | Grows weekly; real count recorded in `docs/edge_case_examples.md` |
| People register | `https://cricsheet.org/register/people.csv` | Unique player IDs + cross-reference IDs (e.g. Cricinfo) |
| Format docs | `https://cricsheet.org/format/json` | Read this once fully, it's the data contract |

**Key advantage:** every match file includes `info.registry.people`, which maps each player's name to a **unique Cricsheet ID**. All joins use this ID. No fuzzy name matching is needed.

**Known coverage gap:** Cricsheet withholds a small number of T20Is (mainly involving Afghanistan). Your career totals will not exactly match ESPNcricinfo for some players. Document this in the README.

### JSON structure (the fields this project uses)

```
info:
  balls_per_over          # usually 6; never assume it
  overs                   # scheduled overs (20)
  dates[], season, venue, city
  team_type               # "international" | "club"
  match_type              # "T20" for BOTH PSL and T20Is (verified Week 1) — distinguish by team_type
  match_type_number       # official T20I number (internationals only) — useful vs Cricinfo / E43
  gender
  event: {name, match_number, stage, group}
  teams[], players{team: [names]}, registry.people{name: id}
  toss: {winner, decision}
  outcome:
    winner, by{runs|wickets|innings}
    method                # "D/L" | "VJD" | "Awarded" | "1st innings score" | "Lost fewer wickets"
    result                # "no result" | "tie" | "draw"
    eliminator            # team that won the super over
    bowl_out              # team that won a bowl-out (old T20Is)
  missing[]               # e.g. powerplay info missing
  supersubs{}

innings[]:
  team
  overs[]: {over (0-INDEXED), deliveries[]}
  powerplays[]: {from, to, type}     # e.g. from 0.1 to 5.6, "mandatory"
  target: {runs, overs}              # chase target (DLS-revised if applicable)
  penalty_runs: {pre, post}
  miscounted_overs: {over_no: {balls, umpire}}
  absent_hurt[]
  super_over: true                   # only on super-over innings

delivery:
  batter, non_striker, bowler
  runs: {batter, extras, total, non_boundary?}   # non_boundary=true → 4/6 was all-run or overthrows
  extras: {wides, noballs, byes, legbyes, penalty}   # only keys that occurred
  wickets[]: {kind, player_out, fielders[]: {name, substitute?}}
  replacements: {match[]: {in, out, team, reason}, role[]: {in, out?, role, reason}}
  review: {batter, by, decision, umpire?, umpires_call?}
```

Official wicket `kind` values: `bowled`, `caught`, `caught and bowled`, `lbw`, `stumped`, `run out`, `retired hurt`, `hit wicket`, `obstructing the field`, `hit the ball twice`, `handled the ball`, `timed out`. Handle `retired out` and `retired not out` defensively as well, since they appear in real-world data.

---

## 3. Architecture

```
Cricsheet ZIPs
     │   EXTRACT: download, unzip, hash-compare (picks up NEW and REVISED files)
     ▼
data/raw/{psl,t20i}/*.json                ← raw, untouched
     │   TRANSFORM 1: Python parser → 9 flat tables + data-issues log
     ▼
DuckDB raw.*  (matches, match_players, innings, powerplays, deliveries,
               wickets, fielders, replacements, parse_issues)
     │   TRANSFORM 2: dbt — cricket rules, edge cases, tests, reconciliation
     ▼
staging → intermediate (ball/innings level) → marts (player, phase, baselines, impact)
     │
     ├──► notebooks/insights.ipynb   (statistics, charts)
     └──► Streamlit dashboard
```

---

## 4. Repo Structure

```
pslToIntFormPred/
├── PLAN.md
├── docs/
│   └── edge_case_examples.md         # generated in Week 1
├── extract/
│   ├── download.py
│   └── hunt_edge_cases.py
├── load/
│   ├── parse.py
│   └── load_duckdb.py
├── dbt_cricket/
│   ├── dbt_project.yml
│   ├── profiles.yml
│   ├── seeds/
│   │   ├── full_members.csv          # 12 ICC full members
│   │   ├── team_aliases.csv          # raw team name → canonical
│   │   ├── venue_aliases.csv         # raw venue → canonical venue, city, country
│   │   └── player_nationality.csv    # manual labels for uncapped PSL players (Week 5)
│   ├── macros/
│   │   └── balls_to_overs.sql
│   ├── models/
│   │   ├── sources.yml
│   │   ├── staging/
│   │   │   ├── stg_matches.sql
│   │   │   ├── stg_innings.sql
│   │   │   ├── stg_deliveries.sql
│   │   │   ├── stg_wickets.sql
│   │   │   └── stg_fielders.sql
│   │   ├── intermediate/
│   │   │   ├── int_deliveries_enriched.sql   # phase, free hit, chase context, opposition
│   │   │   ├── int_batting_innings.sql
│   │   │   ├── int_bowling_innings.sql
│   │   │   └── int_fielding_innings.sql
│   │   └── marts/
│   │       ├── dim_player.sql
│   │       ├── dim_match.sql
│   │       ├── fct_player_comp_stats.sql
│   │       ├── fct_player_phase_stats.sql
│   │       ├── fct_player_year_stats.sql
│   │       ├── fct_league_baselines.sql
│   │       ├── mart_player_impact.sql
│   │       └── mart_psl_vs_t20i.sql
│   ├── packages.yml                   # dbt_utils (Week 4)
│   └── tests/                         # custom data tests (Week 4)
├── flows/pipeline.py
├── dashboard/app.py
├── analysis/                          # one script per insight + toolkit.py (Week 5)
├── docs/insights/                     # generated charts (PNG), write-ups (MD) and CSVs
├── data/                              # gitignored
│   ├── manifest.json                  # file hashes (kept OUTSIDE raw/)
│   ├── raw/{psl,t20i}/*.json
│   ├── register/people.csv
│   └── cricket.duckdb                 # lives in data/ so the Docker volume persists it
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## 5. Setup

Windows / PowerShell, from `D:\pslToIntFormPred` (Python 3.13):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install requests pandas duckdb jupyter            # Weeks 1–2 only
git init
```

Install the rest when the week needs it (keeps `requirements.txt` lean and avoids early dependency fights):

| Week | Packages |
|---|---|
| 3 | `dbt-duckdb` |
| 5 | `scipy statsmodels scikit-learn plotly` |
| 6 | `prefect streamlit` |

`.gitignore` is a committed file (data/, *.duckdb, .venv/, __pycache__/, dbt target/logs/packages). Pin with `pip freeze > requirements.txt` at the end of each week.

---

## 6. The Cricket Rulebook (every rule the pipeline must encode)

These rules follow standard cricket scoring conventions (the same ones ESPNcricinfo uses). **Each rule maps to a column or model**, so reviewers can see exactly where it lives.

### 6.1 Balls

| # | Rule | Implementation |
|---|---|---|
| B1 | A **legal ball** has no wide and no no-ball | `is_legal_ball = wides = 0 and noballs = 0` |
| B2 | A **ball faced** by the batter is anything except a wide. **No-balls count as faced** | `is_ball_faced = wides = 0` |
| B3 | An over has `balls_per_over` legal balls (6), but can contain **more deliveries** because of wides and no-balls | Number deliveries with `delivery_seq`; count legal balls separately |
| B4 | Umpires occasionally **miscount** an over (5 or 7 legal balls) | Use `innings.miscounted_overs`; never assume 6 |
| B5 | Over numbers in the source are **0-indexed** | `over_number = over + 1` for display |
| B6 | Overs notation **3.4 means 3 overs + 4 balls (22 balls)**, not 3.4 decimal | Store balls; convert only for display (`balls_to_overs` macro) |
| B7 | Target overs like **35.1 mean 35 overs + 1 ball** | `overs_to_balls()` in parser |

### 6.2 Runs and extras

| # | Rule | Implementation |
|---|---|---|
| R1 | `runs.total = runs.batter + runs.extras` | Test: `assert_runs_add_up` |
| R2 | `runs.extras = wides + noballs + byes + legbyes + penalty` | Test: `assert_extras_add_up` |
| R3 | **Batter's runs** = `runs.batter` only (bat runs, including runs off a no-ball) | `runs_batter` |
| R4 | **Bowler is charged** with bat runs + wides + no-balls. **Not** byes, leg-byes or penalty runs | `runs_conceded = runs_batter + wides + noballs` |
| R5 | A wide that runs away for 4 is recorded as **5 wides** (all charged to the bowler) | Covered by R4 |
| R6 | Byes or leg-byes **off a no-ball**: the bowler is charged only the no-ball | Covered by R4 |
| R7 | **Penalty runs** (5) go to the team only, never to batter or bowler. They can also be added before or after an innings (`penalty_runs.pre/post`) | Excluded from player stats; included in team totals |
| R8 | A **four or six counts as a boundary** only if it actually reached the rope. All-run fours and overthrows are flagged `non_boundary` | `is_four = runs_batter = 4 and not non_boundary` |
| R9 | Batter runs of **5 or 7** come from overthrows; they aren't boundaries | Covered by R8 |
| R10 | **Team total** = sum of `runs.total` + innings penalty runs | `stg_innings.total_runs` |

### 6.3 Wickets and dismissals

| # | Rule | Implementation |
|---|---|---|
| W1 | **Bowler gets credit** only for: bowled, caught, caught and bowled, lbw, stumped, hit wicket | `is_bowler_wicket` |
| W2 | **Not bowler wickets:** run out, retired hurt, retired out, obstructing the field, hit the ball twice, handled the ball, timed out | Same |
| W3 | **Counts as a dismissal for batting average:** everything except **retired hurt / retired not out** | `is_dismissal` |
| W4 | **Retired out counts as out** (dismissal) but not as a bowler wicket | `is_dismissal = true`, `is_bowler_wicket = false` |
| W5 | The **player out may be the non-striker** (run out, including backing up too far) | Always use `player_out`, never assume the striker |
| W6 | A batter can be **dismissed without facing a ball**: run out as non-striker, stumped/run out off a wide, timed out | Batting innings built from all appearances (§6.4) |
| W7 | **Stumped off a wide** is credited to the bowler even though it isn't a legal ball | `is_bowler_wicket` doesn't depend on legality |
| W8 | **More than one wicket entry on one delivery** is possible (e.g. a retirement and a run out) | Parser keeps **every** wicket in a separate `wickets` table |
| W9 | On a **free hit** (ball after a no-ball) the batter can't be out bowled, caught, lbw, stumped or hit wicket | Derived `is_free_hit`; test that no such wickets occur on free hits |
| W10 | Maximum **10 dismissals per innings** (retired hurt doesn't count) | Test: `assert_max_10_dismissals` |

### 6.4 Batting stats

| # | Rule | Implementation |
|---|---|---|
| BT1 | A player **batted** in an innings if they appeared as batter, non-striker **or** were dismissed (timed out) | `int_batting_innings` built from all three |
| BT2 | A player in the XI who never appeared **did not bat (DNB)** and is not an innings | Not in `int_batting_innings` |
| BT3 | **Batting position** = order of first appearance; at the first ball, striker = 1 and non-striker = 2 | `row_number()` over `(delivery_seq, role_order)` |
| BT4 | **Not out** = batted and not dismissed (including retired hurt) | `is_not_out` |
| BT5 | A batter who **retires hurt and returns** has **one innings**, not two | Group by `match, innings, player` |
| BT6 | **Average** = runs ÷ dismissals; **null if 0 dismissals** (never infinity) | `nullif(dismissals, 0)` |
| BT7 | **Strike rate** = 100 × runs ÷ balls faced | B2 rule for balls |
| BT8 | **Duck** = dismissed for 0; **golden duck** = out on first ball faced; **diamond duck** = out without facing | Flags in `int_batting_innings` |
| BT9 | **50** = 50–99; **100** = 100+ (a 100 is not also a 50) | Flags |
| BT10 | **Highest score** shows `*` if not out | `hs_display` |
| BT11 | **Dot ball (batting)** = ball faced with 0 bat runs | `is_dot_faced` |

### 6.5 Bowling stats

| # | Rule | Implementation |
|---|---|---|
| BW1 | **Balls bowled** = legal balls only | B1 |
| BW2 | **Economy** = 6 × runs conceded ÷ legal balls | R4 + BW1 |
| BW3 | **Bowling average** = runs conceded ÷ bowler wickets; **strike rate** = legal balls ÷ wickets | W1 |
| BW4 | A **maiden** = a complete over **by one bowler** with 0 runs conceded (byes and leg-byes allowed; no wides or no-balls) | `int_bowling_innings` maiden logic |
| BW5 | If a bowler is **injured or suspended mid-over**, the over is shared; **neither bowler gets a maiden** | `count(distinct bowler_id) = 1` |
| BW6 | **Dot ball (bowling)** = legal ball with 0 runs conceded | `is_dot_bowled` |
| BW7 | **Best figures** = most wickets, then fewest runs | `arg_max` ordering |
| BW8 | **3w / 4w / 5w hauls** per innings | Flags |
| BW9 | A bowler can't bowl more than **20% of overs** (4 in a full T20, fewer in reduced matches) | Test (warn): `assert_bowler_over_limit` |
| BW10 | **Wides and no-balls** are tracked as discipline metrics per 100 balls | Columns |

### 6.6 Fielding

| # | Rule | Implementation |
|---|---|---|
| F1 | **Caught** → catch credited to the named fielder | `stg_fielders` |
| F2 | **Caught and bowled** → catch credited to the **bowler** (no fielder listed) | Special case |
| F3 | **Stumped** → stumping credited to the keeper | Fielder from wicket |
| F4 | **Run out** → every listed fielder gets a run-out involvement; can have **0, 1 or 2+** fielders | Handled as a list |
| F5 | **Substitute fielders**: catches tracked separately, not added to the player's main record | `is_substitute` |
| F6 | **Wicketkeeper** isn't labelled in the data; infer from stumpings, and note it as a limitation | `inferred_keeper` |

### 6.7 Match and innings level

| # | Rule | Implementation |
|---|---|---|
| M1 | **Super overs** don't count toward any player stats | Exclude `is_super_over` innings |
| M2 | A **tie decided by super over** is a tie on the scorecard; `outcome.eliminator` is the winner for win/loss | `super_over_winner` |
| M3 | **No result after play**: individual stats **still count** (official convention); excluded from win/loss | Keep in player stats, flag in match stats |
| M4 | **Abandoned without a ball**: no innings; doesn't count as a match played | `n_innings = 0` |
| M5 | **Awarded / forfeited** matches: exclude | `method = 'Awarded'` |
| M6 | **D/L or VJD**: targets revised; match is **reduced** | `is_reduced` |
| M7 | Reduced matches have a **shorter powerplay**; use the `powerplays` field, not the hard-coded 1–6 | `int_deliveries_enriched` |
| M8 | **Chase target** = `innings.target.runs` (already includes the +1, and is DLS-revised if applicable) | `stg_innings.target_runs` |
| M9 | **Bowl-outs** (old T20Is) decide results only, with no player stats | Ignored for stats |
| M10 | `team_type`, `match_type` and `gender` must be what you expect: PSL = club, T20I = international, both male, `match_type = 'T20'` for both (verified in Week 1) | Tests |

### 6.8 Phases

| # | Rule | Implementation |
|---|---|---|
| P1 | Full 20-over innings: **powerplay = overs 1–6, middle = 7–15, death = 16–20** | `phase` |
| P2 | Reduced innings: powerplay comes from the `powerplays` field. Middle and death are **not comparable**, so they're labelled `reduced` and excluded from phase analysis | `phase = 'reduced'` |
| P3 | If powerplay info is listed in `info.missing`, fall back to the rule-based powerplay **only for full-length innings** | `pp_source` column |

---

## 7. Edge Case Catalogue

Every edge case gets: **how it appears in the data → how we handle it → how we test it.**

| # | Edge case | Appears in data as | Handling | Test |
|---|---|---|---|---|
| E1 | Wide | `extras.wides ≥ 1` | Not faced, not legal, charged to bowler | rules R4/B2 |
| E2 | No-ball | `extras.noballs = 1` | Faced, not legal, 1 + bat runs charged to bowler | R4 |
| E3 | Wide to the boundary | `wides = 5` | All 5 charged to bowler | R4 |
| E4 | Byes/leg-byes off a no-ball | `noballs = 1, byes = n` | Bowler charged 1 | R4 |
| E5 | Penalty runs during play | `extras.penalty = 5` | Team only | R7 |
| E6 | Penalty runs pre/post innings | `innings.penalty_runs` | Added to team total only | reconciliation |
| E7 | All-run four / overthrow four | `runs.non_boundary = true` | Not a boundary | R8 |
| E8 | 5 or 7 bat runs | `runs.batter in (5, 7)` | Not a boundary | R8 |
| E9 | Stumped off a wide | wide + `kind = stumped` | Bowler wicket; batter dismissed with 0 extra balls faced | W7 |
| E10 | Run out off a wide / no-ball | extras + `run out` | Dismissal, not bowler wicket | W2 |
| E11 | Non-striker run out | `player_out = non_striker` | Dismissal goes to non-striker | W5 |
| E12 | Two wicket entries on one ball | `len(wickets) = 2` | Both kept | W8 |
| E13 | Retired hurt, then returns | `retired hurt`, later appears again | One innings; out only if later dismissed | BT5 |
| E14 | Retired out | `kind = retired out` | Dismissal, not bowler wicket | W4 |
| E15 | Timed out | Player in wickets, never batter/non-striker | Innings with 0 balls, dismissed | BT1 |
| E16 | Handled ball / hit twice / obstructing | `kind` values | Dismissal, not bowler wicket | W2 |
| E17 | Batter only ever non-striker | Appears only in `non_striker` | Counts as an innings (0 balls) | BT1 |
| E18 | In the XI but didn't bat | In `info.players` only | DNB | BT2 |
| E19 | Bowler leaves mid-over | Two bowlers in one over | No maiden for either | BW5 |
| E20 | Bowler suspended (dangerous bowling) | `replacements.role` | Same as E19; log reason | BW5 |
| E21 | Miscounted over | `innings.miscounted_overs` | Don't force 6 balls | B4 |
| E22 | Concussion / tactical / COVID substitute | `replacements.match` | Stats go to the player who actually played each ball | logged |
| E23 | Substitute fielder catch | `fielders[].substitute` | Tracked separately | F5 |
| E24 | Run out with no fielder recorded | `fielders` missing | Dismissal counted; no fielding credit | F4 |
| E25 | Caught and bowled | `kind = caught and bowled` | Catch to the bowler | F2 |
| E26 | Super over | `innings.super_over = true` | Excluded from stats | M1 |
| E27 | Multiple super overs | Several super-over innings | All excluded; `eliminator` decides | M2 |
| E28 | Bowl-out | `outcome.bowl_out` | Result only | M9 |
| E29 | No result after play | `result = no result` with deliveries | Stats count, no win/loss | M3 |
| E30 | Abandoned without a ball | **No file at all** in Cricsheet (e.g. KK v MS, 2 Mar 2018); Cricinfo still counts it in Mat once the toss is made | Not a match played; explains Mat = Cricinfo − 1 | golden record |
| E31 | Awarded match | `method = Awarded` | Excluded | M5 |
| E32 | D/L or VJD | `outcome.method` | `is_reduced`; excluded from phase analysis | M6 |
| E33 | Reduced before start (e.g. 10 overs a side) | `target.overs < overs`, short `powerplays` | `is_reduced` | M7 |
| E34 | Powerplay info missing | `info.missing` | Rule-based fallback for full innings only | P3 |
| E35 | Innings ends early (all out / chase complete) | Fewer legal balls | Natural; no special casing | — |
| E36 | Same name, different players | Different registry IDs | Always join on ID | unique test |
| E37 | Name missing from registry | Lookup fails | Logged to `raw.parse_issues`; pipeline continues | `assert_no_parse_issues` |
| E38 | Team name variants | e.g. abbreviations across years | `team_aliases` seed | accepted values |
| E39 | Venue name variants | "X Stadium" vs "X Stadium, City" | `venue_aliases` seed (with country) | not-null country |
| E40 | Season label ≠ calendar year | e.g. PSL 2020 playoffs played in Nov 2020; split seasons | Use `match_date` for time analysis, `season` only for grouping | — |
| E41 | PSL played at neutral (UAE) venues | Venue country ≠ Pakistan | `venue_country` from seed | — |
| E42 | Associate-nation opposition | Opponent not in full members | `opp_is_full_member` | — |
| E43 | Withheld T20Is | Missing matches. **Cricsheet withholds every Afghanistan match** (since Nov 2024, about 166 men's T20Is), so Rashid Khan has 1 T20I here (World XI) | Documented; explains T20I match-count gaps in the golden record | `docs/golden_record.md` |
| E44 | Revised source file | Same filename, new content (`meta.revision`) | Hash-based extraction re-downloads it | manifest |
| E45 | Division by zero | 0 dismissals / 0 balls | `nullif` → null | range tests |
| E46 | Tiny samples | e.g. 12 balls | Minimum thresholds everywhere | — |
| E47 | `balls_per_over ≠ 6` | Only if you add The Hundred | Always use the field | — |
| E48 | Wrong file mixed in | Female or ODI match | Assert `gender`, `match_type`, `team_type` | M10 |
| E49 | Malformed JSON file | Parse error | Log file + error, skip, continue | issues count |
| E50 | Byes off a no-ball scored as no-balls (old convention) | `noballs` = 2 or 5 (22 balls, e.g. `psl_1075999`) | Still one illegal ball; all charged to bowler as recorded | accepted values on `noballs` |
| E52 | Played match missing from Cricsheet | KK v PZ, 11 Feb 2016 (Cricinfo 959193): gap in IDs, both teams one league match short | Documented; tiny effect (Imad Wasim: 2 balls, 2 overs) | golden record |
| E53 | Two players merged under one registry ID | One ID plays for two countries with signs of two people (e.g. `0a4736eb`: Asif Ali of Pakistan *and* Asif Ali of Bahrain) | `seeds/player_id_splits.csv` + `stg_player_id_map` give the second player his own ID in every staging model; `scripts/check_player_ids.py` sweeps for more | `assert_player_id_splits_applied` |
| E51 | Source error not flagged by Cricsheet | e.g. 7-ball over not in `miscounted_overs`, bowler with 5 overs | Listed in `seeds/known_source_issues.csv`; tests skip listed rows | custom tests |

---

## Week 1 — Extract

### Goals
- [ ] Download both datasets + the people register
- [ ] Read the Cricsheet JSON format page fully
- [ ] Hash-based incremental extraction (catches new **and revised** files)
- [ ] **Verify `gender` / `match_type` / `team_type` values** and fix M10 + `assert_match_types` to match
- [ ] Find a real example of at least 10 edge cases from §7 → `docs/edge_case_examples.md`

### `extract/download.py`

See the file. Behaviour:
- Downloads each ZIP, MD5-hashes every match JSON, and writes a file only when it is **new, revised (E44), or missing locally** (deleted files are restored).
- Reports **withdrawn** matches (in the manifest but no longer in the ZIP) and drops them from the manifest; the local copy is kept for inspection.
- Manifest lives at `data/manifest.json` (**outside** `data/raw/`, so `glob("*.json")` over raw never picks it up) and is written atomically **after each competition**.
- Also downloads `register/people.csv` to `data/register/` (needed in Week 5 for Cricinfo IDs).
- Returns `{comp: {new, revised, withdrawn}}`, which Week 2's incremental load can use.

### `extract/hunt_edge_cases.py`

See the file. Scans `data/raw/{psl,t20i}/*.json` (UTF-8 explicitly — Windows defaults to cp1252) and writes `docs/edge_case_examples.md` with:
- files per competition (the real match counts),
- every `gender × match_type × team_type` combination (E48, M10),
- each edge case with its §7 ID, file count and example files, and the list of §7 IDs **searched for but not found**.

Covers E1–E17, E19–E34, E37, E49. (E18, E35, E36, E38–E47 are not detectable from a single file or need seeds; they are handled in later weeks.)

**Week 1 results (Nov 2026 pull):** 357 PSL + 3,657 T20I files, all `male / T20`. Every edge case searched for was found except these. **Not found:** E13 (no retired-hurt batter ever returned), E15 (timed out), E30 (Cricsheet doesn't publish matches abandoned without a ball), E37 (every name is in the registry) and E49 (no malformed files). Keep the code for all five anyway: the data can change. Notable: 1 match with multiple super overs (`1485939`), 3 Awarded matches, 130 D/L, 5 `retired not out`, 2 bowl-outs. Full table in `docs/edge_case_examples.md`.

This output becomes a great table for your README ("edge cases found in the real data").

---

## Week 2 — Parse & Load

### Goals
- [ ] Parse into 9 tables (nothing thrown away; raw stays raw)
- [ ] Keep super overs in raw with a flag (filter later in dbt)
- [ ] Log data problems instead of crashing
- [ ] Load into DuckDB

### `load/parse.py`

```python
import json
import pathlib


def overs_to_balls(overs, bpo=6):
    """35.1 overs -> 211 balls (cricket notation, not decimal). Edge case B7."""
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
    out = {k: [] for k in ["matches", "match_players", "innings", "powerplays",
                           "deliveries", "wickets", "fielders", "replacements", "parse_issues"]}

    logged = set()

    def pid(name):
        if name is None:
            return None
        if name not in reg and name not in logged:            # edge case E37, once per match+name
            logged.add(name)
            out["parse_issues"].append({"match_id": match_id, "issue": "name_not_in_registry",
                                        "detail": name})
        return reg.get(name)

    outcome, event = info.get("outcome", {}), info.get("event", {})
    by = outcome.get("by", {})
    bpo = info.get("balls_per_over", 6)
    innings_list = m.get("innings", [])

    out["matches"].append({
        "match_id": match_id, "competition": comp, "source_file": path.name,
        "data_version": m.get("meta", {}).get("data_version"),
        "revision": m.get("meta", {}).get("revision"),
        "match_date": info["dates"][0], "season": str(info.get("season")),
        "venue_raw": info.get("venue"), "city": info.get("city"),
        "gender": info.get("gender"), "team_type": info.get("team_type"),
        "match_type": info.get("match_type"),
        "match_type_number": info.get("match_type_number"),
        "balls_per_over": bpo, "scheduled_overs": info.get("overs"),
        "event_name": event.get("name"), "event_stage": event.get("stage"),
        "match_number": event.get("match_number"),
        "team1_raw": info["teams"][0], "team2_raw": info["teams"][1],
        "toss_winner": info.get("toss", {}).get("winner"),
        "toss_decision": info.get("toss", {}).get("decision"),
        "winner": outcome.get("winner"),
        "win_by_runs": by.get("runs"), "win_by_wickets": by.get("wickets"),
        "result": outcome.get("result"), "method": outcome.get("method"),
        "super_over_winner": outcome.get("eliminator"),
        "bowl_out_winner": outcome.get("bowl_out"),
        "player_of_match": ",".join(info.get("player_of_match", [])),
        "missing_info": json.dumps(info.get("missing", [])),
        "n_innings": len(innings_list),
    })

    for team, names in info.get("players", {}).items():
        for name in names:
            out["match_players"].append({"match_id": match_id, "team_raw": team,
                                         "player_id": pid(name), "player_name": name})

    for inn_no, inn in enumerate(innings_list, start=1):
        target, pen = inn.get("target", {}), inn.get("penalty_runs", {})
        out["innings"].append({
            "match_id": match_id, "innings": inn_no, "batting_team_raw": inn["team"],
            "is_super_over": bool(inn.get("super_over", False)),
            "target_runs": target.get("runs"),
            "target_balls": overs_to_balls(target.get("overs"), bpo),
            "penalty_pre": pen.get("pre", 0), "penalty_post": pen.get("post", 0),
            "miscounted_overs": json.dumps(inn.get("miscounted_overs", {})),
            "absent_hurt": ",".join(inn.get("absent_hurt", [])),
        })
        for pp in inn.get("powerplays", []):
            out["powerplays"].append({"match_id": match_id, "innings": inn_no,
                                      "pp_from": pp["from"], "pp_to": pp["to"], "pp_type": pp["type"]})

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
                out["deliveries"].append({
                    **base,
                    "over": over["over"], "delivery_in_over": i,
                    "legal_ball_in_over": legal_in_over if is_legal else None,
                    "batter_id": pid(d["batter"]), "non_striker_id": pid(d["non_striker"]),
                    "bowler_id": pid(d["bowler"]),
                    "runs_batter": runs["batter"], "runs_extras": runs["extras"],
                    "runs_total": runs["total"],
                    "non_boundary": bool(runs.get("non_boundary", False)),
                    "wides": ex.get("wides", 0), "noballs": ex.get("noballs", 0),
                    "byes": ex.get("byes", 0), "legbyes": ex.get("legbyes", 0),
                    "penalty": ex.get("penalty", 0),
                    "has_review": "review" in d,
                })
                for w_no, w in enumerate(d.get("wickets", []), start=1):   # ALL wickets (E12)
                    out["wickets"].append({**base, "wicket_no_on_ball": w_no, "kind": w["kind"],
                                           "player_out_id": pid(w["player_out"]),
                                           "bowler_id": pid(d["bowler"])})
                    for f in w.get("fielders", []):
                        name = f.get("name")
                        out["fielders"].append({**base, "wicket_no_on_ball": w_no, "kind": w["kind"],
                                                "fielder_name": name,
                                                "fielder_id": reg.get(name),   # subs may be unregistered
                                                "is_substitute": bool(f.get("substitute", False))})
                reps = d.get("replacements", {})
                for r in reps.get("match", []):
                    out["replacements"].append({**base, "rep_type": "match", "player_in": r.get("in"),
                                                "player_out": r.get("out"), "reason": r.get("reason"),
                                                "role": None})
                for r in reps.get("role", []):
                    out["replacements"].append({**base, "rep_type": "role", "player_in": r.get("in"),
                                                "player_out": r.get("out"), "reason": r.get("reason"),
                                                "role": r.get("role")})
    return out
```

### `load/load_duckdb.py`

```python
import pathlib
import duckdb
import pandas as pd
from parse import parse_match

RAW_DIR = pathlib.Path("data/raw")
TABLES = ["matches", "match_players", "innings", "powerplays", "deliveries",
          "wickets", "fielders", "replacements", "parse_issues"]


def main(db_path="data/cricket.duckdb"):
    acc = {t: [] for t in TABLES}
    for comp in ["psl", "t20i"]:
        for path in sorted((RAW_DIR / comp).glob("*.json")):
            try:
                parsed = parse_match(path, comp)
                for t in TABLES:
                    acc[t].extend(parsed[t])
            except Exception as e:                                       # E49
                acc["parse_issues"].append({"match_id": f"{comp}_{path.stem}",
                                            "issue": "parse_failed", "detail": repr(e)})

    con = duckdb.connect(db_path)
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")
    for t in TABLES:
        df = pd.DataFrame(acc[t]) if acc[t] else pd.DataFrame({"match_id": pd.Series(dtype=str)})
        con.register("df", df)
        con.execute(f"CREATE OR REPLACE TABLE raw.{t} AS SELECT * FROM df")
        con.unregister("df")
        print(f"raw.{t:15s} {len(df):>10,} rows")
    con.close()


if __name__ == "__main__":
    main()
```

> The code above is the outline. The real files (`load/parse.py`, `load/load_duckdb.py`) also keep player **names** next to IDs, record `match_type_number`, `event_group`, `supersubs`, `win_by_innings`, `target_overs`, `list_order` and replacement player IDs, and create every table with **explicit column types**, so empty or all-null columns still get the right schema.

> A full reload of ~4,000 files takes about 1.5 minutes (mostly JSON parsing). Once the project works end to end, upgrade to **incremental loads** using the change list from `download.py` (delete + reinsert rows for those match IDs).

### Validation (`load/validate.py`)
Runs consistency checks and prints scorecards with Cricinfo links. Cricsheet file names are Cricinfo match IDs. Pass match IDs to check other matches: `python load/validate.py psl_1527595 t20i_1550710`.

- [x] Match counts per competition are as expected (357 PSL, 2016-02 → 2026-05; 3,657 T20I, 2005-02 → 2026-11)
- [x] `raw.parse_issues` is empty
- [x] R1/R2 hold on every delivery; every batter, bowler and dismissed player has a registry ID; no duplicate delivery keys; all matches are male/T20 with the expected `team_type`
- [x] 3 matches checked by hand against ESPNcricinfo scorecards (team totals, top scorer, best bowler): PSL 2026 final (`psl_1527595`), PAK v SL Oct 2026 (`t20i_1550710`), D/L match LQ v KK 2025 (`psl_1475261`). All match.

**Known source quirks found:**
- `t20i_1495657` (Romania v Luxembourg): the file says won by 46 runs, but the innings are 178 v 133 (target 179). This is a source typo, which is why `assert_margin_consistency` is a warning, not an error.
- 5 teams list 10 players and 19 list 12 (substitutes listed). Don't assume exactly 11 per side.

---

## Week 3 — dbt Core Models

### How it was built (differences from the outline below)

The real models in `dbt_cricket/` follow the outline below but fix several problems the real data exposed:

- **Run dbt from the repo root:** `dbt build --project-dir dbt_cricket --profiles-dir dbt_cricket`. The DuckDB path in `profiles.yml` is `data/cricket.duckdb` (override with `CRICKET_DB`). A `generate_schema_name` macro keeps schemas named exactly `seeds / staging / intermediate / marts`.
- **NULL flags bug:** `method = 'Awarded'` is NULL (not false) for normal matches, and `not NULL` filtered out every non-D/L match. All flags in `stg_matches` are now `coalesce(..., false)`.
- **Powerplay boundaries count deliveries, not legal balls.** `pp_to` values like `5.9` or `0.8` exist, so the phase logic compares the part after the point with `delivery_in_over`.
- **Source quirk:** 11 T20Is say `overs = 50`. Staging caps `scheduled_overs` at 20 for T20 (raw value kept as `scheduled_overs_raw`); otherwise they would be wrongly flagged reduced.
- **Free-hit chain done now (was a Week 4 item):** a delivery is a free hit if, walking back and skipping wides, the first non-wide delivery was a no-ball (`last_value(... ignore nulls)`).
- **Opposition is a grain, not a separate mart:** `fct_player_comp_stats` and `mart_player_impact` have `opposition = 'all' | 'full_members'`. `mart_player_impact` also has `phase` (`'all'` + each phase), built with grouping sets.
- **Extra models:** `int_innings_context` (shared per-innings context) and `raw.people` (register, loaded by `load_duckdb.py`) for `dim_player.cricinfo_id`.
- **Seeds:** `venue_aliases.csv` is drafted by `scripts/build_venue_seed.py` (246 raw names → 232 grounds, each with a country; renamed grounds merged), then reviewed by hand. `team_aliases.csv` only needs `Swaziland → Eswatini`. `country` is the real country, except Caribbean grounds = West Indies.

**Week 3 results:**
- 4,011 matches and 905,497 deliveries count for stats (3 awarded matches and super overs excluded).
- Batting runs and bowling runs conceded reconcile with ball-by-ball totals in **all 7,961 innings** (0 mismatches).
- No innings has more than 10 dismissals.
- 458 PSL players; **68 qualified batters and 54 qualified bowlers** (≥ 200 balls in both PSL and T20I).
- **Free-hit finding:** 5 "illegal" wickets on free hits, all 2007–2013. Before Oct 2015 only *front-foot* no-balls gave a free hit, and the data doesn't say which kind. The W9 test must only check matches from 2015-10-01 onwards.
- 1 batting position 12 (substitute), as BT3 expects.

### Setup

```bash
dbt init dbt_cricket        # choose duckdb
```

`profiles.yml`:

```yaml
dbt_cricket:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: ../data/cricket.duckdb
      threads: 4
```

`models/sources.yml`:

```yaml
version: 2
sources:
  - name: raw
    schema: raw
    tables:
      - name: matches
      - name: match_players
      - name: innings
      - name: powerplays
      - name: deliveries
      - name: wickets
      - name: fielders
      - name: replacements
      - name: parse_issues
```

### Seeds

`seeds/full_members.csv`:

```csv
team
Afghanistan
Australia
Bangladesh
England
India
Ireland
New Zealand
Pakistan
South Africa
Sri Lanka
West Indies
Zimbabwe
```

`seeds/team_aliases.csv` (fill in as you find variants): `raw_name,canonical_name`
`seeds/venue_aliases.csv`: `raw_venue,venue,city,country` (start with a `select distinct venue_raw` query and label each one, around 150 rows)

### Macro: `macros/balls_to_overs.sql`

```sql
{% macro balls_to_overs(balls, bpo=6) %}
    concat(floor({{ balls }} / {{ bpo }})::int, '.', ({{ balls }} % {{ bpo }})::int)
{% endmacro %}
```

### `staging/stg_matches.sql`

```sql
with m as (select * from {{ source('raw', 'matches') }}),
inn as (
    select match_id,
           bool_or(target_balls is not null
                   and target_balls < m.scheduled_overs * m.balls_per_over) as has_short_target
    from {{ source('raw', 'innings') }} i
    join {{ source('raw', 'matches') }} m using (match_id)
    where not i.is_super_over
    group by 1
)
select
    m.*,
    cast(m.match_date as date)                          as match_dt,
    year(cast(m.match_date as date))                    as match_year,
    coalesce(t1.canonical_name, m.team1_raw)            as team1,
    coalesce(t2.canonical_name, m.team2_raw)            as team2,
    coalesce(v.venue, m.venue_raw)                      as venue,
    v.country                                           as venue_country,
    (m.n_innings = 0)                                   as is_abandoned_no_ball,   -- M4
    (m.result = 'no result')                            as is_no_result,           -- M3
    (m.method = 'Awarded')                              as is_awarded,             -- M5
    (m.result = 'tie')                                  as is_tie,
    (m.method in ('D/L', 'VJD') or coalesce(inn.has_short_target, false)) as is_reduced,  -- M6/E33
    coalesce(m.winner, m.super_over_winner, m.bowl_out_winner)            as effective_winner
from m
left join inn using (match_id)
left join {{ ref('team_aliases') }} t1 on t1.raw_name = m.team1_raw
left join {{ ref('team_aliases') }} t2 on t2.raw_name = m.team2_raw
left join {{ ref('venue_aliases') }} v on v.raw_venue = m.venue_raw
```

### `staging/stg_innings.sql`

```sql
with i as (select * from {{ source('raw', 'innings') }}),
runs as (
    select match_id, innings,
           sum(runs_total)                                  as runs_from_deliveries,
           sum(case when wides = 0 and noballs = 0 then 1 else 0 end) as legal_balls
    from {{ source('raw', 'deliveries') }}
    group by 1, 2
)
select
    i.*,
    coalesce(a.canonical_name, i.batting_team_raw)                         as batting_team,
    coalesce(r.runs_from_deliveries, 0) + i.penalty_pre + i.penalty_post    as total_runs,   -- R10
    r.legal_balls
from i
left join runs r using (match_id, innings)
left join {{ ref('team_aliases') }} a on a.raw_name = i.batting_team_raw
```

### `staging/stg_deliveries.sql`

```sql
select
    d.*,
    d.over + 1                                                   as over_number,        -- B5
    (d.wides = 0 and d.noballs = 0)                              as is_legal_ball,      -- B1
    (d.wides = 0)                                                as is_ball_faced,      -- B2
    d.runs_batter + d.wides + d.noballs                          as runs_conceded,      -- R4
    (d.runs_batter = 4 and not d.non_boundary)                   as is_four,            -- R8
    (d.runs_batter = 6 and not d.non_boundary)                   as is_six,
    (d.wides = 0 and d.runs_batter = 0)                          as is_dot_faced,       -- BT11
    (d.wides = 0 and d.noballs = 0 and d.runs_batter = 0)        as is_dot_bowled       -- BW6
from {{ source('raw', 'deliveries') }} d
```

### `staging/stg_wickets.sql`

```sql
select
    w.*,
    w.kind in ('bowled', 'caught', 'caught and bowled', 'lbw',
               'stumped', 'hit wicket')                          as is_bowler_wicket,   -- W1/W2
    w.kind not in ('retired hurt', 'retired not out')            as is_dismissal        -- W3/W4
from {{ source('raw', 'wickets') }} w
```

### `staging/stg_fielders.sql`

```sql
-- F1, F3, F4, F5 from fielder rows
select match_id, innings, delivery_seq, wicket_no_on_ball, kind,
       fielder_id, fielder_name, is_substitute
from {{ source('raw', 'fielders') }}
union all
-- F2: caught and bowled -> catch to the bowler
select match_id, innings, delivery_seq, wicket_no_on_ball, kind,
       bowler_id as fielder_id, null as fielder_name, false as is_substitute
from {{ source('raw', 'wickets') }}
where kind = 'caught and bowled'
```

### `intermediate/int_deliveries_enriched.sql`

Adds match context, phase, free hit, chase pressure and opposition.

```sql
with d as (select * from {{ ref('stg_deliveries') }}),
m as (select * from {{ ref('stg_matches') }}),
i as (select * from {{ ref('stg_innings') }}),
pp as (
    select match_id, innings, max(pp_to) as pp_to          -- e.g. 5.6 → powerplay ends after over index 5
    from {{ source('raw', 'powerplays') }}
    where pp_type = 'mandatory'
    group by 1, 2
),
base as (
    select
        d.*,
        m.competition, m.match_dt, m.match_year, m.season, m.venue, m.venue_country,
        m.is_reduced, m.is_no_result, m.balls_per_over, m.scheduled_overs,
        i.batting_team, i.target_runs, i.target_balls,
        case when i.batting_team = m.team1 then m.team2 else m.team1 end as bowling_team,

        -- P1-P3: phase
        case
            when m.is_reduced and pp.pp_to is not null and d.over <= floor(pp.pp_to) then 'powerplay'
            when m.is_reduced then 'reduced'
            when pp.pp_to is not null and d.over <= floor(pp.pp_to) then 'powerplay'
            when d.over < 6  then 'powerplay'
            when d.over < 15 then 'middle'
            else 'death'
        end                                                     as phase,
        case when pp.pp_to is null then 'rule' else 'data' end  as pp_source,

        -- W9: free hit = previous delivery was a no-ball, or previous was a free hit that was itself a wide/no-ball
        lag(d.noballs) over w                                   as prev_noballs,

        -- chase context (runs and legal balls BEFORE this delivery)
        sum(d.runs_total) over w_before                         as runs_before,
        sum(d.is_legal_ball::int) over w_before                 as legal_balls_before
    from d
    join m using (match_id)
    join i using (match_id, innings)
    left join pp using (match_id, innings)
    where not i.is_super_over                                    -- M1
      and not m.is_awarded                                       -- M5
    window w as (partition by d.match_id, d.innings order by d.delivery_seq),
           w_before as (partition by d.match_id, d.innings order by d.delivery_seq
                        rows between unbounded preceding and 1 preceding)
)
select
    b.*,
    coalesce(b.prev_noballs, 0) > 0                                     as is_free_hit_simple,
    case when b.innings = 2 and b.target_runs is not null then
        b.target_runs - coalesce(b.runs_before, 0) end                  as runs_needed,
    case when b.innings = 2 and b.target_balls is not null then
        b.target_balls - coalesce(b.legal_balls_before, 0) end          as balls_left,
    case when b.innings = 2 and b.target_balls - coalesce(b.legal_balls_before, 0) > 0 then
        round(6.0 * (b.target_runs - coalesce(b.runs_before, 0))
              / (b.target_balls - coalesce(b.legal_balls_before, 0)), 2) end as required_rr,
    (fm.team is not null)                                               as opp_is_full_member
from base b
left join {{ ref('full_members') }} fm on fm.team = b.bowling_team
```

> **Free-hit chains (done):** the built model skips wides when walking back, so chains (a wide or no-ball on a free hit) carry over. Tested by the `free_hit_chain` unit test and by `assert_free_hit_matches_reference` (an independent ASOF-join version).

### `intermediate/int_batting_innings.sql`

One row per batter per innings, built from **all appearances** (BT1, BT3, E15, E17).

```sql
with d as (select * from {{ ref('int_deliveries_enriched') }}),
w as (
    select w.*
    from {{ ref('stg_wickets') }} w
    join (select distinct match_id, innings from d) x using (match_id, innings)   -- drops super overs
),
apps as (
    select match_id, innings, batter_id      as player_id, delivery_seq, 0 as role_order from d
    union all
    select match_id, innings, non_striker_id as player_id, delivery_seq, 1 as role_order from d
    union all
    select match_id, innings, player_out_id  as player_id, delivery_seq, 2 as role_order from w
),
first_app as (
    select match_id, innings, player_id, min(delivery_seq * 10 + role_order) as first_key
    from apps where player_id is not null
    group by all
),
pos as (
    select *, row_number() over (partition by match_id, innings order by first_key) as batting_position
    from first_app
),
bat as (
    select match_id, innings, batter_id as player_id,
           sum(runs_batter)         as runs,
           sum(is_ball_faced::int)  as balls_faced,
           sum(is_four::int)        as fours,
           sum(is_six::int)         as sixes,
           sum(is_dot_faced::int)   as dots_faced,
           min(case when is_ball_faced then delivery_seq end) as first_ball_seq
    from d group by all
),
outs as (
    select match_id, innings, player_out_id as player_id,
           max(is_dismissal::int) = 1                          as is_out,           -- BT5: retired hurt then out
           arg_max(kind, delivery_seq)                         as dismissal_kind,
           max(case when is_dismissal then delivery_seq end)   as out_seq
    from w group by all
)
select
    p.match_id, p.innings, p.player_id, p.batting_position,
    coalesce(b.runs, 0)         as runs,
    coalesce(b.balls_faced, 0)  as balls_faced,
    coalesce(b.fours, 0)        as fours,
    coalesce(b.sixes, 0)        as sixes,
    coalesce(b.dots_faced, 0)   as dots_faced,
    coalesce(o.is_out, false)   as is_out,
    not coalesce(o.is_out, false) as is_not_out,                                   -- BT4
    o.dismissal_kind,
    coalesce(o.is_out, false) and coalesce(b.runs, 0) = 0                        as is_duck,         -- BT8
    coalesce(o.is_out, false) and coalesce(b.runs, 0) = 0 and b.balls_faced = 1  as is_golden_duck,
    coalesce(o.is_out, false) and coalesce(b.balls_faced, 0) = 0                 as is_diamond_duck,
    coalesce(b.runs, 0) between 50 and 99                                        as is_fifty,        -- BT9
    coalesce(b.runs, 0) >= 100                                                   as is_hundred
from pos p
left join bat b using (match_id, innings, player_id)
left join outs o using (match_id, innings, player_id)
```

### `intermediate/int_bowling_innings.sql`

```sql
with d as (select * from {{ ref('int_deliveries_enriched') }}),
overs as (
    select match_id, innings, over,
           count(distinct bowler_id)   as n_bowlers,
           any_value(bowler_id)        as bowler_id,
           sum(is_legal_ball::int)     as legal,
           sum(runs_conceded)          as rc,
           any_value(balls_per_over)   as bpo
    from d group by all
),
maidens as (                                                           -- BW4/BW5
    select match_id, innings, bowler_id, count(*) as maidens
    from overs
    where n_bowlers = 1 and legal >= bpo and rc = 0
    group by all
),
wk as (
    select w.match_id, w.innings, w.bowler_id, sum(w.is_bowler_wicket::int) as wickets
    from {{ ref('stg_wickets') }} w
    join (select distinct match_id, innings from d) x using (match_id, innings)
    group by all
),
agg as (
    select match_id, innings, bowler_id,
           sum(is_legal_ball::int)                                    as balls_bowled,
           sum(runs_conceded)                                          as runs_conceded,
           sum(is_dot_bowled::int)                                     as dots_bowled,
           sum((is_four or is_six)::int)                               as boundaries_conceded,
           sum((wides > 0)::int)                                       as wides_bowled,
           sum((noballs > 0)::int)                                     as noballs_bowled,
           count(distinct over)                                        as overs_touched
    from d group by all
)
select
    a.*,
    coalesce(wk.wickets, 0)   as wickets,
    coalesce(mx.maidens, 0)   as maidens,
    coalesce(wk.wickets, 0) >= 3 as is_3w,
    coalesce(wk.wickets, 0) >= 4 as is_4w,
    coalesce(wk.wickets, 0) >= 5 as is_5w
from agg a
left join wk using (match_id, innings, bowler_id)
left join maidens mx using (match_id, innings, bowler_id)
```

### `intermediate/int_fielding_innings.sql`

```sql
select match_id, innings, fielder_id as player_id,
       sum((kind in ('caught', 'caught and bowled') and not is_substitute)::int) as catches,
       sum((kind = 'stumped')::int)                                              as stumpings,
       sum((kind = 'run out')::int)                                              as run_out_involvements,
       sum((kind = 'caught' and is_substitute)::int)                             as sub_catches,
       sum((kind = 'stumped')::int) > 0                                          as inferred_keeper   -- F6
from {{ ref('stg_fielders') }}
where fielder_id is not null
group by all
```

### `marts/fct_player_comp_stats.sql`

Career line per **player × competition**, in the same shape as an ESPNcricinfo profile.

```sql
with bi as (
    select b.*, m.competition from {{ ref('int_batting_innings') }} b
    join {{ ref('stg_matches') }} m using (match_id)
),
bo as (
    select b.*, m.competition from {{ ref('int_bowling_innings') }} b
    join {{ ref('stg_matches') }} m using (match_id)
),
bat as (
    select player_id, competition,
           count(*)                                  as bat_innings,
           sum(is_not_out::int)                      as not_outs,
           sum(runs)                                 as runs,
           sum(balls_faced)                          as balls_faced,
           max(runs)                                 as highest_score,
           arg_max(is_not_out, runs * 2 + is_not_out::int) as hs_not_out,   -- ties: prefer the not-out innings
           sum(is_out::int)                          as dismissals,
           sum(fours)                                as fours,
           sum(sixes)                                as sixes,
           sum(dots_faced)                           as dots_faced,
           sum(is_fifty::int)                        as fifties,
           sum(is_hundred::int)                      as hundreds,
           sum(is_duck::int)                         as ducks
    from bi group by all
),
bowl as (
    select bowler_id as player_id, competition,
           count(*)                     as bowl_innings,
           sum(balls_bowled)            as balls_bowled,
           sum(runs_conceded)           as runs_conceded,
           sum(wickets)                 as wickets,
           sum(maidens)                 as maidens,
           sum(dots_bowled)             as dots_bowled,
           sum(boundaries_conceded)     as boundaries_conceded,
           sum(wides_bowled)            as wides_bowled,
           sum(noballs_bowled)          as noballs_bowled,
           sum(is_4w::int)              as four_w,
           sum(is_5w::int)              as five_w,
           arg_max(concat(wickets, '/', runs_conceded), wickets * 1000 - runs_conceded) as best_figures   -- BW7
    from bo group by all
)
select
    coalesce(bat.player_id, bowl.player_id)        as player_id,
    coalesce(bat.competition, bowl.competition)    as competition,
    bat.* exclude (player_id, competition),
    concat(highest_score, case when hs_not_out then '*' else '' end)     as hs_display,           -- BT10
    round(1.0 * runs / nullif(dismissals, 0), 2)                          as batting_avg,          -- BT6
    round(100.0 * runs / nullif(balls_faced, 0), 2)                       as strike_rate,          -- BT7
    round(100.0 * (fours + sixes) / nullif(balls_faced, 0), 2)            as boundary_pct,
    round(100.0 * dots_faced / nullif(balls_faced, 0), 2)                 as dot_pct_faced,
    round(1.0 * balls_faced / nullif(fours + sixes, 0), 2)                as balls_per_boundary,
    bowl.* exclude (player_id, competition),
    {{ balls_to_overs('balls_bowled') }}                                  as overs_display,        -- B6
    round(6.0 * runs_conceded / nullif(balls_bowled, 0), 2)               as economy,              -- BW2
    round(1.0 * runs_conceded / nullif(wickets, 0), 2)                    as bowling_avg,          -- BW3
    round(1.0 * balls_bowled / nullif(wickets, 0), 2)                     as bowling_sr,
    round(100.0 * dots_bowled / nullif(balls_bowled, 0), 2)               as dot_pct_bowled,
    round(100.0 * (wides_bowled + noballs_bowled) / nullif(balls_bowled, 0), 2) as extras_per_100
from bat
full outer join bowl using (player_id, competition)
```

Build these the same way:
- `fct_player_phase_stats` (add `phase` to the grain; exclude `phase = 'reduced'`)
- `fct_player_year_stats` (add `match_year`; used for era and time-window analysis)

### `marts/fct_league_baselines.sql`

The "average player" in each league, year and phase. This is the foundation for fair comparisons.

```sql
select competition, match_year, phase,
       sum(runs_batter)::double / sum(is_ball_faced::int)          as bat_runs_per_ball,
       sum((is_four or is_six)::int)::double / sum(is_ball_faced::int) as boundary_rate,
       sum(is_dot_faced::int)::double / sum(is_ball_faced::int)    as dot_rate,
       sum(runs_conceded)::double / sum(is_legal_ball::int)        as conceded_per_ball,
       count(*)                                                    as deliveries
from {{ ref('int_deliveries_enriched') }}
where phase <> 'reduced'
group by all
```

### `marts/mart_player_impact.sql`: the flagship metric

**Runs Above Average per 100 balls (RAA/100):** how many more runs a batter scores than an average batter would have scored **on the same kind of balls** (same league, same year, same phase). It works like "expected goals" in football.

```sql
with d as (
    select d.*, b.bat_runs_per_ball, b.conceded_per_ball
    from {{ ref('int_deliveries_enriched') }} d
    join {{ ref('fct_league_baselines') }} b using (competition, match_year, phase)
)
select
    batter_id as player_id, competition,
    sum(is_ball_faced::int)                                                              as balls,
    round(100.0 * sum(case when is_ball_faced then runs_batter - bat_runs_per_ball end)
          / nullif(sum(is_ball_faced::int), 0), 2)                                        as raa_per_100
from d
group by all
-- Bowling equivalent: runs saved per 24 balls = 24 * avg(conceded_per_ball - runs_conceded) over legal balls
```

### `marts/mart_psl_vs_t20i.sql`

One row per player, with PSL and T20I side by side. It includes an **all-opposition** and a **full-member-only** T20I version, plus qualification flags (minimum 200 balls faced or bowled in both competitions).

---

## Week 4 — Edge Cases, Tests & Reconciliation

This week turns a hobby project into a professional one. **Data that has been tested is data people trust.**

### Schema tests (`models/**/schema.yml`)

```yaml
version: 2
models:
  - name: stg_wickets
    columns:
      - name: kind
        tests:
          - accepted_values:
              values: ['bowled','caught','caught and bowled','lbw','stumped','run out',
                       'retired hurt','retired out','retired not out','hit wicket',
                       'obstructing the field','hit the ball twice','handled the ball','timed out']
  - name: int_deliveries_enriched
    columns:
      - name: phase
        tests:
          - accepted_values: {values: ['powerplay','middle','death','reduced']}
  - name: dim_player
    columns:
      - name: player_id
        tests: [unique, not_null]
  - name: int_batting_innings
    tests:
      - dbt_utils.unique_combination_of_columns:
          combination_of_columns: [match_id, innings, player_id]
```

(Add `dbt_utils` via `packages.yml`.)

### Custom data tests (`tests/`): each returns failing rows

| Test file | Checks | Rule |
|---|---|---|
| `assert_runs_add_up.sql` | `runs_total = runs_batter + runs_extras` | R1 |
| `assert_extras_add_up.sql` | `runs_extras = wides + noballs + byes + legbyes + penalty` | R2 |
| `assert_max_10_dismissals.sql` | ≤ 10 dismissals per innings | W10 |
| `assert_legal_balls_per_over.sql` | ≤ `balls_per_over` legal balls unless listed in `miscounted_overs` | B4 |
| `assert_no_illegal_free_hit_wickets.sql` | No bowled/caught/lbw/stumped/hit wicket on a free hit | W9 |
| `assert_bowler_over_limit.sql` (warn) | No bowler > 4 overs in a full innings | BW9 |
| `assert_chase_consistency.sql` | If won by wickets → chasing total ≥ target | M8 |
| `assert_margin_consistency.sql` (warn) | Non-DLS, won by runs → inn1 total − inn2 total = margin | R10 |
| `assert_no_super_over_in_stats.sql` | No super-over deliveries in enriched model | M1 |
| `assert_match_types.sql` | PSL = club/T20/male, T20I = international/T20/male | M10 |
| `assert_no_parse_issues.sql` (warn) | `raw.parse_issues` is empty | E37/E49 |
| `assert_strike_rate_range.sql` | SR within 0–400 for players with ≥ 30 balls | sanity |
| `assert_batting_positions.sql` (warn) | Batting position ≤ 11 (12 allowed with a concussion sub) | BT3 |

Example: `tests/assert_chase_consistency.sql`

```sql
with i2 as (
    select i.match_id, i.total_runs, i.target_runs
    from {{ ref('stg_innings') }} i
    where i.innings = 2 and not i.is_super_over and i.target_runs is not null
)
select m.match_id, i2.total_runs, i2.target_runs
from {{ ref('stg_matches') }} m
join i2 using (match_id)
where m.win_by_wickets is not null
  and i2.total_runs < i2.target_runs
```

Example: `tests/assert_margin_consistency.sql`

```sql
{{ config(severity = 'warn') }}
with t as (
    select match_id,
           max(case when innings = 1 then total_runs end) as inn1,
           max(case when innings = 2 then total_runs end) as inn2
    from {{ ref('stg_innings') }}
    where not is_super_over
    group by 1
)
select m.match_id, t.inn1, t.inn2, m.win_by_runs
from {{ ref('stg_matches') }} m join t using (match_id)
where m.win_by_runs is not null and m.method is null
  and t.inn1 - t.inn2 <> m.win_by_runs
```

### Golden-record reconciliation

Choose **10 players** (mix of batters, bowlers, keepers and an all-rounder) and compare your career numbers with ESPNcricinfo:

| Player | Comp | Metric | Ours | Cricinfo | Diff | Explained by |
|---|---|---|---|---|---|---|
| … | T20I | Runs | | | | e.g. withheld match |

Put this table in the README. It shows reviewers you checked your numbers against an independent source.

### How it was built and what it found
- **dbt_utils 1.4.1** via `packages.yml` (`dbt deps`). Schema tests live in `models/{staging,intermediate,marts}/schema.yml` (dbt 1.10+ `data_tests:` / `arguments:` syntax).
- **17 custom tests** in `tests/`: the 13 above plus `assert_no_awarded_in_stats` (M5), `assert_free_hit_matches_reference` (W9, an independent ASOF-join re-derivation), and `assert_batting_reconciles` / `assert_bowling_reconciles` (per-innings batting and bowling sum back to the ball-by-ball data).
- **Unit test** `models/intermediate/unit_tests.yml`: a hand-written over with a no-ball → wide → no-ball → legal free-hit chain, plus an innings boundary.
- **`seeds/known_source_issues.csv`**: source errors that Cricsheet itself doesn't flag. Tests skip the listed rows, so a new problem still fails. It lists:
  - a 7-ball over (`t20i_1298152`);
  - the Romania margin (`t20i_1495657`);
  - 3 associate bowlers credited with 5 overs.
- Other findings:
  - `noballs` can be 2 or 5, from byes off a no-ball under the old convention (E50).
  - The economy range test only applies to bowlers with 30+ balls (1 ball for 9 runs is an economy of 54).
  - **No Afghanistan matches at all** (E43).
- **Result: `dbt build` → PASS=95 WARN=0 ERROR=0** (4 seeds, 18 models, 72 data tests, 1 unit test).
- Golden record: `python scripts/golden_record.py` writes `docs/golden_record.md` with our numbers for 10 players (Babar, Fakhar, Rossouw, Rizwan, Sarfaraz, Shaheen, Haris Rauf, Shadab, Imad, Pollard). The Cricinfo column is filled in by hand.

### Week 4 checklist
- [x] All schema tests pass
- [x] All custom tests pass (warn-level failures investigated and documented)
- [x] Free-hit chain logic tested (implemented in Week 3; W9 test only from 2015-10-01)
- [x] Golden-record table completed for 10 players: every difference explained (Afghanistan, abandoned-without-a-ball, one missing 2016 PSL match, Cricinfo truncation)
- [x] `docs/edge_case_examples.md` lists a real match ID for every edge case found

---

## Week 5 — Insights That Impress

### What makes an insight impressive
1. **It surprises people**, or it puts a number on something everyone argues about.
2. **It's fair**: adjusted for era, phase and opposition, so nobody can dismiss it in one reply.
3. **It's honest about uncertainty**: confidence intervals and sample sizes are shown.
4. **It fits in one chart and one sentence.**

> **Rule:** never write the headline before running the numbers. If a result is "no relationship," that's a headline too ("PSL form tells selectors almost nothing about X").

### Statistical toolkit (set up once, reuse everywhere)

```python
import numpy as np
from scipy.stats import spearmanr

def bootstrap_ci(x, y, stat=lambda a, b: spearmanr(a, b)[0], n=2000, seed=42):
    rng = np.random.default_rng(seed)
    x, y = np.asarray(x), np.asarray(y)
    vals = [stat(x[idx], y[idx]) for idx in (rng.integers(0, len(x), len(x)) for _ in range(n))]
    return np.percentile(vals, [2.5, 97.5])
```

**Ground rules:**
- Minimum samples: ≥ 200 balls faced or bowled per competition (sensitivity check at 100 and 300)
- Report **Spearman** correlation (robust to outliers) and Pearson, each with bootstrap 95% CIs
- Use **era- and phase-adjusted** metrics (RAA/100) as well as raw strike rate
- Mention **selection bias**: only players good enough to be picked have T20I numbers, which tends to **weaken** the correlations you measure (range restriction). Say this explicitly; it's the kind of point that impresses data scientists.

---

### Insight 1: The PSL "Exchange Rate"

**Question:** If a player strikes at 150 in the PSL, what should we expect in T20Is?

**Method:**
1. For players qualified in both competitions, compute the ball-weighted ratio of T20I SR to PSL SR.
2. Repeat **within the same time window** (PSL and T20I balls from the same calendar years) to remove era effects.
3. Compare with the league-wide baseline ratio from `fct_league_baselines`.
4. Repeat by phase (powerplay, middle, death).

**Chart:** a "currency converter" bar chart: 1 PSL run per ball → X T20I runs per ball, overall and by phase, with CI error bars.

**Headline template:** *"A PSL strike rate converts to about X% of itself in internationals. The biggest drop is in the [phase] overs."*

---

### Insight 2: What actually translates (and what's noise)

**Question:** Which PSL stats predict their T20I equivalent?

**Method:** For qualified players, Spearman correlation (with CI) between PSL and T20I for: strike rate, average, boundary %, dot %, balls per boundary, RAA/100; and for bowlers economy, dot %, bowling SR, extras per 100.

**Chart:** a horizontal bar chart of correlations with CIs, sorted. Show the "noisy" stats in grey.

**Why it lands:** fans argue about averages, but your data may show which skills really carry across. Whatever the result, it's a clear, quotable ranking.

---

### Insight 3: How many balls before a strike rate means anything?

**Question:** When a youngster has a big PSL season, is it real or luck?

**Method (split-half reliability):** For each player, randomly split their PSL balls into two halves and compute SR in each half. Across players, correlate half A with half B. Repeat for sample sizes of 50, 100, 200, 400 and 800 balls. Find the sample size where reliability reaches 0.5 and 0.7.

```python
def split_half_r(ball_df, n_balls, metric_fn, trials=200, seed=0):
    rng = np.random.default_rng(seed)
    eligible = ball_df.groupby("player_id").filter(lambda g: len(g) >= 2 * n_balls)
    rs = []
    for _ in range(trials):
        a, b = [], []
        for _, g in eligible.groupby("player_id"):
            s = g.sample(2 * n_balls, random_state=int(rng.integers(1e9)))
            a.append(metric_fn(s.iloc[:n_balls])); b.append(metric_fn(s.iloc[n_balls:]))
        rs.append(spearmanr(a, b)[0])
    return np.median(rs)
```

**Chart:** a reliability curve (x = balls, y = reliability), with one line each for strike rate, boundary % and dot %.

**Headline template:** *"A batter's PSL strike rate needs about N balls (roughly K seasons) before it says more about the player than about luck."* This is useful for selectors and very shareable.

---

### Insight 4: The regression-to-the-mean trap

**Question:** What happens after a breakout PSL season?

**Method:** Find "breakout" seasons (top 10% RAA/100 with ≥ 100 balls). Track the same players' next PSL season and their T20Is in the following 12 months. Compare with a matched group of average seasons.

**Chart:** a slope chart from breakout season to next season to T20Is.

**Headline template:** *"Players with a breakout PSL season kept about X% of their edge the next year."*

---

### Insight 5: The tempo gap (Pakistan vs overseas players)

**Question:** Do Pakistani batters change tempo between the PSL and internationals more than overseas PSL players do when they play for their own countries?

**Method:**
1. Nationality: a player's T20I team (from `match_players`).
2. For qualified **top-order (positions 1–3)** batters, compute the change in SR and in RAA/100 from PSL to T20I, using the same time window.
3. Compare the Pakistani group with the overseas group, with bootstrap CIs on the difference.
4. Break it down by phase, since anchoring usually shows up in the middle overs.

**Chart:** a dumbbell chart, one row per player (PSL SR → T20I SR), coloured by group.

**Why it lands:** it puts numbers on a long-running debate. **Keep it neutral:** present the data and let readers draw conclusions. Mention role differences (anchoring is sometimes a team instruction).

---

### Insight 6: The weak-opposition inflation index

**Question:** How much of a player's T20I record comes from matches against associate nations?

**Method:** For each qualified player, compute T20I RAA/100 (or economy) **against full members only** and **against all teams**. The difference is the "inflation index."

**Chart:** a scatter plot of all-opposition vs full-member-only numbers, with a diagonal line; players far from the line are labelled.

**Bonus:** rerun Insight 2 on full-member-only T20I stats. Does PSL become a **better** predictor once weak opposition is removed? That shows how strong the PSL is as a competition.

---

### Insight 7: Death overs and pressure

**Question:** Do PSL finishers and death bowlers keep performing when it matters internationally?

**Method:**
- Death-over RAA/100 for batters and runs saved per 24 balls for bowlers, PSL vs T20I.
- **Pressure balls:** second innings, `required_rr > 10` or `balls_left ≤ 30`. Compare each player's pressure performance with their normal performance in each competition.

**Chart:** a 2×2 quadrant (PSL pressure performance vs T20I pressure performance), with named players.

**Headline template:** *"Death bowling is the most transferable skill in the PSL"* (or the least transferable, depending on what you find).

---

### Insight 8: The scoring revolution (era effect)

**Question:** How much has T20 scoring changed, and does it change who looks good?

**Method:** Runs per over by year, for each league and phase (from `fct_league_baselines`). Then rank players by raw SR and by era-adjusted RAA/100, and show who moves most.

**Chart:** a line chart of run rate by year (PSL vs T20I), plus a "biggest movers when era-adjusted" table.

**Why it lands:** it shows that comparing a 2017 strike rate with a 2025 one is unfair, and that your metric corrects for this.

---

### Insight 9: Home and away (UAE vs Pakistan)

**Question:** Did moving the PSL from the UAE to Pakistan change how the league plays?

**Method:** Using `venue_country`, compare run rates, boundary rates and pace vs spin wickets (if you add bowler type, see Stretch Goals) for PSL matches in the UAE vs Pakistan, by phase and era-adjusted.

**Chart:** a side-by-side bar chart by phase.

---

### Insight 10: The selector's report card

**Question:** Do selectors pick the players the PSL data recommends?

**Method:**
1. Rank Pakistan-eligible players by PSL RAA/100 (and runs saved for bowlers). Use T20I team for capped players, and the `player_nationality` seed (manual labels for about 50 top uncapped players).
2. For each, check whether they were capped, when, and how many T20Is they played in the next 12 months.
3. List the **top PSL performers with 0–2 caps** and the **most-capped players with below-average PSL numbers**.

**Chart:** a scatter of PSL impact vs T20I caps.

**Why it lands:** it's the most discussed, most shareable insight. **Present it carefully:** selection depends on fitness, role, team balance and domestic form. Your data covers one input only, so say so.

---

### Insight 11: The adaptation curve

**Question:** How long do PSL players take to settle into international cricket?

**Method:** For capped players, compute RAA/100 relative to their own PSL baseline, in buckets of their 1st–5th, 6th–10th, 11th–20th and 21st+ T20I.

**Chart:** a line chart showing the gap closing (or not) over a career.

---

### Insight 12: The batting-style map

**Question:** Which batting style translates best: anchor, hitter, or the rare player who does both?

**Method:** Plot PSL dot % (x) vs boundary % (y). Divide into four quadrants, then colour each player by their PSL → T20I RAA change.

**Chart:** a quadrant scatter with named players; this is often the most attractive chart in the project.

---

### Which insights to lead with

| Priority | Insight | Why |
|---|---|---|
| ⭐ Lead | 1. Exchange rate | Simple, memorable number |
| ⭐ Lead | 3. Balls-to-meaning | Statistically clever and useful |
| ⭐ Lead | 10. Selector report card | Most shareable in Pakistan |
| Strong | 2, 5, 6, 7 | Depth and fairness |
| Supporting | 4, 8, 9, 11, 12 | Context and visuals |

### Insight card template (use for each in the README and dashboard)

```
HEADLINE:   one sentence with a number
CHART:      one chart
METHOD:     2–3 lines (sample size, adjustment, thresholds)
CAVEAT:     one honest limitation
SO WHAT:    who should care (selectors, franchises, fans)
```

### Week 5 checklist
- [ ] Statistical toolkit (bootstrap CI, split-half) written and tested
- [ ] Insights 1, 2, 3, 10 completed (minimum)
- [ ] At least 3 more insights from 4–12
- [ ] Each insight has an insight card
- [ ] Sensitivity checks: thresholds 100 / 200 / 300 balls; with and without associates; with and without reduced matches
- [ ] Every claim has a CI or sample size beside it

---

## Week 6 — Orchestration, Dashboard & Ship

### Prefect flow: `flows/pipeline.py`

```python
import subprocess
from prefect import flow, task


@task(retries=2, retry_delay_seconds=60)
def extract():
    subprocess.run(["python", "extract/download.py"], check=True)


@task
def load():
    subprocess.run(["python", "load/load_duckdb.py"], check=True)


@task
def transform_and_test():
    subprocess.run(["dbt", "deps", "--project-dir", "dbt_cricket", "--profiles-dir", "dbt_cricket"], check=True)
    subprocess.run(["dbt", "build", "--project-dir", "dbt_cricket", "--profiles-dir", "dbt_cricket"], check=True)


@flow(name="psl-vs-t20i", log_prints=True)
def pipeline():
    extract()
    load()
    transform_and_test()          # tests fail → flow fails → no bad data reaches the dashboard


if __name__ == "__main__":
    pipeline()
```

Schedule weekly with Prefect, or use GitHub Actions:

```yaml
# .github/workflows/pipeline.yml
name: weekly-pipeline
on:
  schedule: [{cron: "0 3 * * 1"}]
  workflow_dispatch:
jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.11"}
      - run: pip install -r requirements.txt
      - run: python flows/pipeline.py
```

### Streamlit dashboard: `dashboard/app.py`

Pages:
- [ ] **Headlines:** the 3 lead insight cards
- [ ] **Exchange rate:** converter widget (enter a PSL SR, get the expected T20I SR with a range)
- [ ] **Player lookup:** career lines in Cricinfo style (PSL vs T20I), phase breakdown, RAA/100
- [ ] **Translation scatter:** PSL vs T20I with toggles for metric, opposition filter and minimum balls
- [ ] **Selector report card:** sortable table
- [ ] **Data quality:** test results, golden-record table, edge cases found (this builds trust)

```python
import duckdb
import plotly.express as px
import streamlit as st

con = duckdb.connect("data/cricket.duckdb", read_only=True)
df = con.execute("select * from main.mart_psl_vs_t20i where qualified_batter").df()

st.title("PSL → International: Does Form Translate?")
metric = st.selectbox("Metric", ["sr", "raa_per_100", "boundary_pct", "dot_pct_faced"])
fig = px.scatter(df, x=f"psl_{metric}", y=f"t20i_{metric}", hover_name="player_name",
                 size="t20i_balls_faced", trendline="ols")
st.plotly_chart(fig, use_container_width=True)
```

### Docker

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["bash", "-c", "python flows/pipeline.py && streamlit run dashboard/app.py --server.address=0.0.0.0"]
```

```yaml
# docker-compose.yml
services:
  app:
    build: .
    ports: ["8501:8501"]
    volumes: ["./data:/app/data"]
```

### README must include
- [ ] One-line pitch + the **single best headline finding**
- [ ] Architecture diagram + dbt lineage graph
- [ ] **Cricket Rulebook summary** (link to §6) and the edge cases found in the real data
- [ ] Data-quality section: test count, golden-record table
- [ ] 3–5 insight cards
- [ ] Dashboard screenshot or GIF
- [ ] `docker compose up` instructions
- [ ] Limitations (withheld matches, no bowler type, selection bias)
- [ ] Credit: Cricsheet

---

## 14. Stretch Goals

- [ ] **Bowler type (pace vs spin):** not in Cricsheet. Use `people.csv` Cricinfo IDs to label bowling styles for qualified bowlers (manually or from a permitted source). This enables matchup analysis (e.g. which batters struggle against spin in T20Is despite PSL success)
- [ ] **More leagues** (IPL, BBL, CPL, SA20, The Hundred). Which league best predicts international success? Note that The Hundred uses `balls_per_over = 5`
- [ ] **SCD Type 2 player-franchise history**
- [ ] **dbt incremental models** for deliveries
- [ ] **Win probability model** (ball-by-ball) → "clutch" metric
- [ ] Deploy to **Streamlit Community Cloud**
- [ ] Port the warehouse to **Postgres or BigQuery**

---

## 15. Presenting the Project

### Resume bullet

> Built an end-to-end cricket analytics pipeline (Python, DuckDB, dbt, Prefect, Docker) processing 4,000+ matches and ~1M deliveries; encoded 60+ official scoring rules and 49 edge cases with 25+ automated data-quality tests and reconciliation against ESPNcricinfo; developed an era- and phase-adjusted impact metric to quantify how PSL performance translates to T20 internationals.

### LinkedIn / blog post structure
1. **Hook:** your best number ("1 PSL run = X international runs").
2. **Three findings,** one chart each.
3. **One surprising finding,** including a "no relationship" result if that's what you found.
4. **How it was built:** 2 lines + architecture image.
5. **Limitations:** 1 line (it builds credibility).
6. Links: GitHub + live dashboard.

### Interview talking points
- Why registry IDs beat name matching (E36, E37)
- Why the bowler isn't charged for byes, and how your tests prove it (R4, R1/R2 tests)
- How you detect **revised** source files, not just new ones (E44)
- Why no-result stats still count, but super-over stats don't (M1, M3)
- Why your correlations probably **understate** the truth (selection bias / range restriction)
- How RAA/100 makes players from different eras and phases comparable

---

## 16. Master Checklist

### Week 1 — Extract
- [ ] Repo, venv, .gitignore
- [ ] Hash-based `download.py` (new + revised + restored files, withdrawn reported, register downloaded)
- [ ] Edge-case hunt script run; `docs/edge_case_examples.md` generated
- [ ] `match_type` values verified; M10 / `assert_match_types` updated

### Week 2 — Parse & Load
- [x] Parser outputs all 9 tables
- [x] Super overs flagged, all wickets kept, replacements and fielders captured
- [x] `parse_issues` reviewed (0 rows)
- [x] 3 scorecards checked by hand

### Week 3 — dbt Core
- [x] Seeds: full members, team aliases, venue aliases
- [x] Staging models encode rules B1–B7, R1–R10, W1–W10
- [x] Batting, bowling and fielding innings models (BT1–BT11, BW1–BW10, F1–F6)
- [x] Phase logic incl. reduced matches (P1–P3)
- [x] Career, phase, year, baseline, impact marts

### Week 4 — Quality
- [x] Schema tests
- [x] 13 custom tests (17 built, plus a unit test)
- [x] Free-hit chain logic (built in Week 3)
- [x] Golden-record reconciliation (10 players)

### Week 5 — Insights
- [x] Toolkit (bootstrap, split-half)
- [x] Lead insights 1, 3, 10 (+ 2)
- [ ] 3+ supporting insights
- [ ] Insight cards + sensitivity checks

### Week 6 — Ship
- [ ] Prefect flow + schedule
- [ ] Streamlit dashboard (6 pages)
- [ ] Dockerized
- [ ] README complete
- [ ] Post published

---

*Data: [Cricsheet](https://cricsheet.org). Format reference: https://cricsheet.org/format/json*
