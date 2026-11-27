-- One row per match, with canonical team/venue names and match-level rule flags (M3-M6, E33).
with m as (
    select
        * replace (
            -- source quirk: a few T20Is say 50 scheduled overs; a T20 innings is never > 20
            case when match_type = 'T20' and scheduled_overs > 20 then 20 else scheduled_overs end
                as scheduled_overs
        ),
        scheduled_overs as scheduled_overs_raw
    from {{ source('raw', 'matches') }}
),

inn as (
    select
        i.match_id,
        bool_or(i.target_balls is not null
                and i.target_balls < m.scheduled_overs * m.balls_per_over) as has_short_target
    from {{ source('raw', 'innings') }} i
    join m using (match_id)
    where not i.is_super_over
    group by 1
)

select
    m.*,
    m.match_date                                            as match_dt,
    year(m.match_date)                                      as match_year,
    coalesce(t1.canonical_name, m.team1_raw)                as team1,
    coalesce(t2.canonical_name, m.team2_raw)                as team2,
    coalesce(v.venue, m.venue_raw)                          as venue,
    v.city                                                  as venue_city,
    v.country                                               as venue_country,
    -- flags are coalesced: result/method are NULL for normal matches, and NULL must mean false
    (m.n_innings = 0)                                       as is_abandoned_no_ball,   -- M4
    coalesce(m.result = 'no result', false)                 as is_no_result,           -- M3
    coalesce(m.method = 'Awarded', false)                   as is_awarded,             -- M5
    coalesce(m.result = 'tie', false)                       as is_tie,
    coalesce(m.method in ('D/L', 'VJD'), false)
        or coalesce(inn.has_short_target, false)            as is_reduced,             -- M6 / E33
    coalesce(m.winner, m.super_over_winner, m.bowl_out_winner) as effective_winner_raw,
    coalesce(w.canonical_name,
             coalesce(m.winner, m.super_over_winner, m.bowl_out_winner)) as effective_winner
from m
left join inn using (match_id)
left join {{ ref('team_aliases') }} t1 on t1.raw_name = m.team1_raw
left join {{ ref('team_aliases') }} t2 on t2.raw_name = m.team2_raw
left join {{ ref('team_aliases') }} w
       on w.raw_name = coalesce(m.winner, m.super_over_winner, m.bowl_out_winner)
left join {{ ref('venue_aliases') }} v on v.raw_venue = m.venue_raw
