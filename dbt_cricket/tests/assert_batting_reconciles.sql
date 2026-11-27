-- Batting per innings adds back up to the ball-by-ball data: runs, balls faced, fours, sixes.
with balls as (
    select match_id, innings,
           sum(runs_batter)          as runs,
           sum(is_ball_faced::int)   as balls_faced,
           sum(is_four::int)         as fours,
           sum(is_six::int)          as sixes
    from {{ ref('int_deliveries_enriched') }}
    group by 1, 2
),

bat as (
    select match_id, innings,
           sum(runs) as runs, sum(balls_faced) as balls_faced,
           sum(fours) as fours, sum(sixes) as sixes
    from {{ ref('int_batting_innings') }}
    group by 1, 2
)

select d.match_id, d.innings, b.match_id as bat_match_id,
       d.runs, b.runs as bat_runs, d.balls_faced, b.balls_faced as bat_balls
from balls d
full outer join bat b on b.match_id = d.match_id and b.innings = d.innings
where d.runs is distinct from b.runs
   or d.balls_faced is distinct from b.balls_faced
   or d.fours is distinct from b.fours
   or d.sixes is distinct from b.sixes
