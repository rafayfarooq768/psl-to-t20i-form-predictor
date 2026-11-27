-- One row per match with the first two (regular) innings side by side.
with inn as (
    select
        match_id,
        max(case when innings = 1 then batting_team end)     as inn1_team,
        max(case when innings = 1 then total_runs end)       as inn1_runs,
        max(case when innings = 1 then wickets_fallen end)   as inn1_wickets,
        max(case when innings = 1 then legal_balls end)      as inn1_balls,
        max(case when innings = 2 then batting_team end)     as inn2_team,
        max(case when innings = 2 then total_runs end)       as inn2_runs,
        max(case when innings = 2 then wickets_fallen end)   as inn2_wickets,
        max(case when innings = 2 then legal_balls end)      as inn2_balls,
        max(case when innings = 2 then target_runs end)      as target_runs,
        count(*) filter (where is_super_over)                as super_over_innings
    from {{ ref('stg_innings') }}
    group by 1
)

select
    m.match_id, m.competition, m.source_file, m.match_dt, m.match_year, m.season,
    m.event_name, m.event_stage, m.match_number, m.match_type_number,
    m.venue, m.venue_city, m.venue_country,
    m.team1, m.team2, m.toss_winner, m.toss_decision,
    m.winner, m.effective_winner, m.win_by_runs, m.win_by_wickets, m.method, m.result,
    m.super_over_winner, m.bowl_out_winner, m.player_of_match,
    m.is_reduced, m.is_no_result, m.is_tie, m.is_awarded, m.is_abandoned_no_ball,
    inn.* exclude (match_id)
from {{ ref('stg_matches') }} m
left join inn using (match_id)
