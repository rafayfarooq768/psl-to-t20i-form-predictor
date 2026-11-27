-- One row per bowler per innings. Rules BW1-BW8, BW10; maidens exclude shared overs (BW5, E19/E20).
with d as (
    select * from {{ ref('int_deliveries_enriched') }}
),

ctx as (
    select * from {{ ref('int_innings_context') }}
),

overs as (
    select match_id, innings, over,
           count(distinct bowler_id)    as n_bowlers,
           any_value(bowler_id)         as bowler_id,
           sum(is_legal_ball::int)      as legal,
           sum(runs_conceded)           as rc,
           any_value(balls_per_over)    as bpo
    from d
    group by all
),

maidens as (                                                -- BW4/BW5
    select match_id, innings, bowler_id, count(*) as maidens
    from overs
    where n_bowlers = 1 and legal >= bpo and rc = 0
    group by all
),

wk as (
    select w.match_id, w.innings, w.bowler_id,
           sum(w.is_bowler_wicket::int) as wickets
    from {{ ref('stg_wickets') }} w
    join ctx using (match_id, innings)
    group by all
),

agg as (
    select match_id, innings, bowler_id,
           sum(is_legal_ball::int)                  as balls_bowled,       -- BW1
           sum(runs_conceded)                       as runs_conceded,      -- R4
           sum(is_dot_bowled::int)                  as dots_bowled,        -- BW6
           sum((is_four or is_six)::int)            as boundaries_conceded,
           sum((wides > 0)::int)                    as wides_bowled,       -- BW10
           sum((noballs > 0)::int)                  as noballs_bowled,
           count(distinct over)                     as overs_touched
    from d
    group by all
)

select
    a.match_id,
    a.innings,
    a.bowler_id                                     as player_id,
    c.competition, c.match_dt, c.match_year, c.season, c.venue_country,
    c.is_reduced, c.is_no_result,
    c.bowling_team                                  as team,
    c.batting_team                                  as opponent,
    c.batting_team_is_full_member                   as opp_is_full_member,
    a.balls_bowled,
    {{ balls_to_overs('a.balls_bowled') }}          as overs_display,
    a.runs_conceded,
    a.dots_bowled,
    a.boundaries_conceded,
    a.wides_bowled,
    a.noballs_bowled,
    a.overs_touched,
    coalesce(wk.wickets, 0)                         as wickets,
    coalesce(mx.maidens, 0)                         as maidens,
    coalesce(wk.wickets, 0) >= 3                    as is_3w,             -- BW8
    coalesce(wk.wickets, 0) >= 4                    as is_4w,
    coalesce(wk.wickets, 0) >= 5                    as is_5w
from agg a
join ctx c using (match_id, innings)
left join wk on wk.match_id = a.match_id and wk.innings = a.innings and wk.bowler_id = a.bowler_id
left join maidens mx on mx.match_id = a.match_id and mx.innings = a.innings and mx.bowler_id = a.bowler_id
