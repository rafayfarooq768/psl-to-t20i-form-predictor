-- One row per delivery that counts for player stats (no super overs M1, no awarded matches M5),
-- enriched with match context, phase (P1-P3), free hit (W9), chase context and opposition.
with d as (
    select * from {{ ref('stg_deliveries') }}
),

m as (
    select * from {{ ref('stg_matches') }}
),

i as (
    select * from {{ ref('stg_innings') }}
),

-- Mandatory powerplay end, e.g. 5.6 = over index 5, delivery 6. The part after the point counts
-- deliveries in the over (wides/no-balls included), so it is compared with delivery_in_over.
pp as (
    select
        match_id,
        innings,
        floor(max(pp_to))::int                                       as pp_end_over,
        round((max(pp_to) - floor(max(pp_to))) * 10)::int            as pp_end_delivery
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
        case when i.batting_team = m.team1 then m.team2 else m.team1 end   as bowling_team,

        case
            when pp.pp_end_over is not null
                 and (d.over < pp.pp_end_over
                      or (d.over = pp.pp_end_over and d.delivery_in_over <= pp.pp_end_delivery))
                then 'powerplay'                                               -- P2/P3: from data
            when pp.pp_end_over is null and not m.is_reduced and d.over < 6
                then 'powerplay'                                               -- P3: rule fallback
            when m.is_reduced then 'reduced'                                   -- P2
            when d.over < 15 then 'middle'                                     -- P1
            else 'death'
        end                                                                    as phase,
        case when pp.pp_end_over is null then 'rule' else 'data' end           as pp_source,

        -- W9 free hit: walking back from the previous delivery and skipping wides, the first
        -- non-wide delivery is a no-ball. (A wide on a free hit keeps the free hit alive.)
        coalesce(
            last_value(case when d.wides = 0 then d.noballs > 0 end ignore nulls) over w_before,
            false)                                                             as is_free_hit,

        -- chase context: runs and legal balls BEFORE this delivery
        coalesce(sum(d.runs_total) over w_before, 0)                           as runs_before,
        coalesce(sum(d.is_legal_ball::int) over w_before, 0)                   as legal_balls_before
    from d
    join m using (match_id)
    join i using (match_id, innings)
    left join pp using (match_id, innings)
    where not i.is_super_over                                                   -- M1
      and not m.is_awarded                                                      -- M5
    window w_before as (
        partition by d.match_id, d.innings
        order by d.delivery_seq
        rows between unbounded preceding and 1 preceding
    )
)

select
    b.*,
    case when b.innings = 2 and b.target_runs is not null
         then b.target_runs - b.runs_before end                                as runs_needed,
    case when b.innings = 2 and b.target_balls is not null
         then b.target_balls - b.legal_balls_before end                        as balls_left,
    case when b.innings = 2 and b.target_balls - b.legal_balls_before > 0
         then round(6.0 * (b.target_runs - b.runs_before)
                    / (b.target_balls - b.legal_balls_before), 2) end          as required_rr,
    (fm_bowl.team is not null)                                                 as bowling_team_is_full_member,
    (fm_bat.team is not null)                                                  as batting_team_is_full_member
from base b
left join {{ ref('full_members') }} fm_bowl on fm_bowl.team = b.bowling_team
left join {{ ref('full_members') }} fm_bat  on fm_bat.team  = b.batting_team
