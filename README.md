# PSL → International: does form translate?

**A run in the Pakistan Super League is worth about 96% of a run in T20 internationals.**
Across 68 batters with enough balls in both, international strike rates come out at 96% of PSL
strike rates (95% range 94–99%). Bowlers concede 94% as many runs an over for their countries.

This project builds the data to answer that properly: an end-to-end pipeline over every PSL match
and every men's T20 international, ball by ball, with cricket's scoring laws written down as rules
and tested on every delivery.

![Dashboard: findings page](docs/img/dashboard-home.png)

## What it found

| | Finding | Write-up |
|---|---|---|
| **96%** | The exchange rate. A PSL strike rate of 140 typically becomes about 135 in T20Is, but individual players range from 119 to 148. It barely changes against full members only, or by phase. | [Insight 1](docs/insights/01_exchange_rate.md) |
| **0.61** | **Dot balls carry over best.** How often a batter fails to score in the PSL predicts his T20I dot-ball rate better than strike rate or average does. For bowlers, economy carries over (0.57) and bowling average hardly does (0.22). | [Insight 2](docs/insights/02_what_translates.md) |
| **~200–300 balls** | **Before a strike rate means anything**, roughly 1.6–2.5 PSL seasons. Economy settles faster (about 160 balls); wicket-taking takes over 1,200. | [Insight 3](docs/insights/03_balls_to_meaning.md) |
| **0.32 vs 0.02** | **Pakistan's selectors follow PSL bowling, not PSL batting tempo.** The link between a Pakistani player's luck-adjusted PSL impact and his T20I caps is 0.32 for bowlers and 0.02 for batters. | [Insight 10](docs/insights/10_selector_report_card.md) |
| **+19%** | **The scoring revolution.** PSL scoring rose from 7.6 to 9.0 runs an over between 2016 and 2026, most of it in the powerplay, which is why every comparison here is adjusted for year and phase. | [Insight 8](docs/insights/08_scoring_revolution.md) |

Also: [weak-opposition inflation](docs/insights/06_weak_opposition.md) (associate-nation games barely
move most records) and [the tempo gap](docs/insights/05_tempo_gap.md) (a few Pakistani openers slow
down for their country, but the gap across all top-order batters is too small to call).

## How it works

```mermaid
flowchart LR
    A[Cricsheet<br/>JSON + people register] -->|extract/download.py<br/>new or changed files only| B[data/raw]
    B -->|load/load_duckdb.py| C[(DuckDB<br/>raw.*)]
    C -->|dbt build| D[staging<br/>scoring rules per ball]
    D --> E[intermediate<br/>innings, phases, free hits]
    E --> F[marts<br/>career stats, impact,<br/>PSL vs T20I]
    F --> G[analysis/<br/>insights + charts]
    F --> H[Streamlit dashboard]
    D -. 74 tests .-> T{all pass?}
    T -- no --> X[flow fails,<br/>dashboard keeps last good data]
```

- **Extract:** downloads Cricsheet's PSL and T20I archives and writes only new or revised files.
- **Load:** parses every match into flat tables in DuckDB (matches, innings, deliveries, wickets,
  fielders, replacements, powerplays).
- **Transform:** dbt, in three layers. Staging encodes the
  [cricket rulebook](PLAN.md#6-the-cricket-rulebook-every-rule-the-pipeline-must-encode): what counts
  as a ball faced, which runs are charged to the bowler, which dismissals credit him, free hits,
  phases, rain-reduced matches. Marts produce Cricinfo-style career lines and an **impact** measure
  that compares every ball with the average for its competition, year and phase.
- **Orchestrate:** a Prefect flow (`flows/pipeline.py`) runs it all; a GitHub Action runs it every
  Monday and fails loudly if any test fails.
- **Serve:** a six-page Streamlit dashboard: findings, an exchange-rate converter, player career
  lines, a "what carries over" explorer, the selector report card and data quality.

```mermaid
flowchart LR
    subgraph staging
      sd[stg_deliveries] ; sw[stg_wickets] ; sm[stg_matches] ; sp[stg_match_players] ; sx[stg_player_id_map]
    end
    subgraph intermediate
      ide[int_deliveries_enriched] ; ib[int_batting_innings] ; iw[int_bowling_innings]
    end
    subgraph marts
      dp[dim_player] ; fl[fct_league_baselines] ; fc[fct_player_comp_stats] ; mi[mart_player_impact] ; mp[mart_psl_vs_t20i]
    end
    sx --> sd & sw & sp
    sd & sm --> ide --> ib & iw
    sw --> ib & iw
    ide --> fl --> mi
    ib & iw --> fc --> mp
    mi --> mp
    sp --> dp --> mp
```

## Can you trust the numbers?

- **74 data tests on every build**, all passing: 18 rule checks written for this project (runs add
  up on every ball, never more than 10 dismissals, no bowler-credited wicket off a free hit, career
  totals reconcile with innings totals, and more), schema tests on keys, links and allowed values,
  and a unit test of the free-hit logic on a hand-made over.
- **53 edge cases** found in the real data and handled, from byes off no-balls to seven-ball overs
  and one registry ID shared by two different players (Asif Ali of Pakistan and Asif Ali of
  Bahrain, now split). See [PLAN.md §7](PLAN.md) and [`docs/player_id_checks.md`](docs/player_id_checks.md).
- **Checked against ESPNcricinfo.** Ten players' PSL and T20I career figures
  ([golden record](docs/golden_record.md)): runs, wickets, highest scores, best figures, catches and
  stumpings match exactly. Every remaining difference has a known cause:

| Cause | Example |
|---|---|
| Afghanistan T20Is withheld at source | Players who faced Afghanistan show fewer T20Is |
| Matches abandoned without a ball | Cricinfo counts them as played; the source has no file |
| One PSL match missing at source | Karachi Kings v Peshawar Zalmi, 11 Feb 2016 |
| Cricinfo truncates, we round | 0.01 gaps in averages and strike rates |

![Dashboard: exchange-rate converter](docs/img/dashboard-exchange-rate.png)

## Run it

With Python 3.13:

```bash
python -m venv .venv && .venv/Scripts/activate      # source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt
python flows/pipeline.py                            # extract, load, dbt build + tests, insights (~10 min)
streamlit run dashboard/app.py
```

`python flows/pipeline.py --serve` keeps it running on a weekly schedule with Prefect.

## Limitations

- **Afghanistan's matches are missing.** Cricsheet has withheld every match involving Afghanistan
  since November 2024 in support of Afghan women cricketers, who have not been allowed to play. It is
  a real loss here: Rashid Khan, Mohammad Nabi, Mujeeb Ur Rahman, Rahmanullah Gurbaz, Naveen-ul-Haq and
  Noor Ahmad have all lit up the PSL, and Afghanistan's rise from associate nation to World Cup
  semi-finalists is one of the best stories in the game. Their PSL records are all here; their
  international ones will return when the data does. We hope that's soon, and that every Afghan
  cricketer, men and women alike, gets to play.
- **Selection bias.** Only players who were picked for their country can be compared, so every
  finding describes players selectors already rated.
- **No bowling type.** Pace or spin isn't in the source data, so there's no matchup analysis.
- **Small groups.** Some comparisons (such as Pakistani vs overseas openers) rest on 10–20 players;
  the write-ups give uncertainty ranges and say when a result is too close to call.

## Project layout

```
extract/      download from Cricsheet
load/         parse JSON into DuckDB
dbt_cricket/  staging, intermediate and marts models, seeds, 74 tests
flows/        Prefect pipeline
analysis/     one script per insight; outputs in docs/insights/
dashboard/    Streamlit app (app.py, theme.py, data.py, views/)
scripts/      golden record, player ID checks, venue seed
PLAN.md       the full plan: rulebook, edge cases, metrics
```

## Credit

Ball-by-ball data from [Cricsheet](https://cricsheet.org), compiled by Stephen Rushe and
volunteers, used under the Open Data Commons Attribution License. Reference figures from
[ESPNcricinfo](https://www.espncricinfo.com).
