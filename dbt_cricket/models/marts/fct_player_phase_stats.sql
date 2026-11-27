-- Batting and bowling per player x competition x phase. Reduced-match balls are excluded (P2).
with d as (
    select * from {{ ref('int_deliveries_enriched') }}
    where phase <> 'reduced'
),

outs as (                                      -- a dismissal belongs to the phase of its delivery
    select d.competition, d.phase, w.player_out_id as player_id, count(*) as dismissals
    from {{ ref('stg_wickets') }} w
    join d using (match_id, innings, delivery_seq)
    where w.is_dismissal
    group by all
),

bwk as (
    select d.competition, d.phase, d.bowler_id as player_id, sum(w.is_bowler_wicket::int) as wickets
    from {{ ref('stg_wickets') }} w
    join d using (match_id, innings, delivery_seq)
    group by all
),

bat as (
    select batter_id as player_id, competition, phase,
           sum(runs_batter)                  as runs,
           sum(is_ball_faced::int)           as balls_faced,
           sum(is_four::int)                 as fours,
           sum(is_six::int)                  as sixes,
           sum(is_dot_faced::int)            as dots_faced
    from d group by all
),

bowl as (
    select bowler_id as player_id, competition, phase,
           sum(is_legal_ball::int)           as balls_bowled,
           sum(runs_conceded)                as runs_conceded,
           sum(is_dot_bowled::int)           as dots_bowled,
           sum((is_four or is_six)::int)     as boundaries_conceded
    from d group by all
),

keys as (
    select player_id, competition, phase from bat
    union
    select player_id, competition, phase from bowl
)

select
    k.player_id, k.competition, k.phase,
    b.runs, b.balls_faced, b.fours, b.sixes, b.dots_faced,
    coalesce(o.dismissals, 0)                                                   as dismissals,
    round(100.0 * b.runs / nullif(b.balls_faced, 0), 2)                         as sr,
    round(1.0 * b.runs / nullif(o.dismissals, 0), 2)                            as batting_avg,
    round(100.0 * (b.fours + b.sixes) / nullif(b.balls_faced, 0), 2)            as boundary_pct,
    round(100.0 * b.dots_faced / nullif(b.balls_faced, 0), 2)                   as dot_pct_faced,
    w.balls_bowled, w.runs_conceded, w.dots_bowled, w.boundaries_conceded,
    coalesce(bw.wickets, 0)                                                     as wickets,
    round(6.0 * w.runs_conceded / nullif(w.balls_bowled, 0), 2)                 as economy,
    round(1.0 * w.balls_bowled / nullif(bw.wickets, 0), 2)                      as bowling_sr,
    round(100.0 * w.dots_bowled / nullif(w.balls_bowled, 0), 2)                 as dot_pct_bowled
from keys k
left join bat b   using (player_id, competition, phase)
left join bowl w  using (player_id, competition, phase)
left join outs o  using (player_id, competition, phase)
left join bwk bw  using (player_id, competition, phase)
