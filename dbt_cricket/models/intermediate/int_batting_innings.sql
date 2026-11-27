-- One row per batter per innings, built from ALL appearances: striker, non-striker, or dismissed
-- without appearing (timed out). Rules BT1-BT9, edge cases E13, E15, E17.
with d as (
    select * from {{ ref('int_deliveries_enriched') }}
),

ctx as (
    select * from {{ ref('int_innings_context') }}
),

w as (
    select w.*
    from {{ ref('stg_wickets') }} w
    join ctx using (match_id, innings)                    -- drops super overs and awarded matches
),

apps as (
    select match_id, innings, batter_id      as player_id, delivery_seq, 0 as role_order from d
    union all
    select match_id, innings, non_striker_id as player_id, delivery_seq, 1 as role_order from d
    union all
    select match_id, innings, player_out_id  as player_id, delivery_seq, 2 as role_order from w
),

first_app as (
    select match_id, innings, player_id,
           min(delivery_seq * 10 + role_order) as first_key
    from apps
    where player_id is not null
    group by all
),

pos as (                                                   -- BT3
    select *,
           row_number() over (partition by match_id, innings order by first_key) as batting_position
    from first_app
),

bat as (
    select match_id, innings, batter_id as player_id,
           sum(runs_batter)                                   as runs,
           sum(is_ball_faced::int)                            as balls_faced,
           sum(is_four::int)                                  as fours,
           sum(is_six::int)                                   as sixes,
           sum(is_dot_faced::int)                             as dots_faced,
           min(case when is_ball_faced then delivery_seq end) as first_ball_seq
    from d
    group by all
),

outs as (
    select match_id, innings, player_out_id as player_id,
           bool_or(is_dismissal)                                  as is_out,    -- BT5
           arg_max(kind, delivery_seq * 10 + wicket_no_on_ball)   as last_wicket_kind,
           max(case when is_dismissal then delivery_seq end)      as out_seq
    from w
    group by all
)

select
    p.match_id,
    p.innings,
    p.player_id,
    c.competition, c.match_dt, c.match_year, c.season, c.venue_country,
    c.is_reduced, c.is_no_result,
    c.batting_team                                      as team,
    c.bowling_team                                      as opponent,
    c.bowling_team_is_full_member                       as opp_is_full_member,
    p.batting_position,
    coalesce(b.runs, 0)                                 as runs,
    coalesce(b.balls_faced, 0)                          as balls_faced,
    coalesce(b.fours, 0)                                as fours,
    coalesce(b.sixes, 0)                                as sixes,
    coalesce(b.dots_faced, 0)                           as dots_faced,
    coalesce(o.is_out, false)                           as is_out,
    not coalesce(o.is_out, false)                       as is_not_out,              -- BT4
    case when o.is_out then o.last_wicket_kind
         when o.last_wicket_kind is not null then o.last_wicket_kind            -- retired hurt / not out
    end                                                 as dismissal_kind,
    coalesce(o.is_out, false) and coalesce(b.runs, 0) = 0                       as is_duck,          -- BT8
    coalesce(o.is_out, false) and coalesce(b.runs, 0) = 0
        and b.balls_faced = 1 and o.out_seq = b.first_ball_seq                  as is_golden_duck,
    coalesce(o.is_out, false) and coalesce(b.balls_faced, 0) = 0                as is_diamond_duck,
    coalesce(b.runs, 0) between 50 and 99                                       as is_fifty,         -- BT9
    coalesce(b.runs, 0) >= 100                                                  as is_hundred
from pos p
join ctx c using (match_id, innings)
left join bat b using (match_id, innings, player_id)
left join outs o using (match_id, innings, player_id)
