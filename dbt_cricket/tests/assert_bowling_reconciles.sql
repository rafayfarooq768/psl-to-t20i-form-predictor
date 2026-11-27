-- Bowling per innings adds back up: runs conceded, legal balls, bowler wickets.
with balls as (
    select e.match_id, e.innings,
           sum(e.runs_conceded)        as runs_conceded,
           sum(e.is_legal_ball::int)   as balls_bowled
    from {{ ref('int_deliveries_enriched') }} e
    group by 1, 2
),

wk as (
    select w.match_id, w.innings, count(*) as wickets
    from {{ ref('stg_wickets') }} w
    join {{ ref('int_deliveries_enriched') }} e using (match_id, innings, delivery_seq)
    where w.is_bowler_wicket
    group by 1, 2
),

bowl as (
    select match_id, innings,
           sum(runs_conceded) as runs_conceded, sum(balls_bowled) as balls_bowled,
           sum(wickets) as wickets
    from {{ ref('int_bowling_innings') }}
    group by 1, 2
)

select d.match_id, d.innings, b.match_id as bowl_match_id,
       d.runs_conceded, b.runs_conceded as bowl_runs,
       d.balls_bowled, b.balls_bowled as bowl_balls,
       coalesce(wk.wickets, 0) as wickets, b.wickets as bowl_wickets
from balls d
left join wk on wk.match_id = d.match_id and wk.innings = d.innings
full outer join bowl b on b.match_id = d.match_id and b.innings = d.innings
where d.runs_conceded is distinct from b.runs_conceded
   or d.balls_bowled  is distinct from b.balls_bowled
   or coalesce(wk.wickets, 0) <> coalesce(b.wickets, 0)
