-- Batting and bowling per player x competition x calendar year (use match_dt, not season: E40).
with bat as (
    select player_id, competition, match_year,
           count(*)                     as bat_innings,
           sum(runs)                    as runs,
           sum(balls_faced)             as balls_faced,
           sum(is_out::int)             as dismissals,
           sum(fours + sixes)           as boundaries,
           sum(dots_faced)              as dots_faced
    from {{ ref('int_batting_innings') }}
    group by all
),

bowl as (
    select player_id, competition, match_year,
           count(*)                     as bowl_innings,
           sum(balls_bowled)            as balls_bowled,
           sum(runs_conceded)           as runs_conceded,
           sum(wickets)                 as wickets,
           sum(dots_bowled)             as dots_bowled
    from {{ ref('int_bowling_innings') }}
    group by all
),

keys as (
    select player_id, competition, match_year from bat
    union
    select player_id, competition, match_year from bowl
)

select
    k.*,
    b.bat_innings, b.runs, b.balls_faced, b.dismissals, b.boundaries, b.dots_faced,
    round(100.0 * b.runs / nullif(b.balls_faced, 0), 2)              as sr,
    round(1.0 * b.runs / nullif(b.dismissals, 0), 2)                 as batting_avg,
    w.bowl_innings, w.balls_bowled, w.runs_conceded, w.wickets, w.dots_bowled,
    round(6.0 * w.runs_conceded / nullif(w.balls_bowled, 0), 2)      as economy
from keys k
left join bat b  using (player_id, competition, match_year)
left join bowl w using (player_id, competition, match_year)
