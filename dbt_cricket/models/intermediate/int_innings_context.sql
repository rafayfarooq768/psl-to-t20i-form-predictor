-- One row per innings that counts for player stats, with the context every per-innings model needs.
select
    match_id,
    innings,
    any_value(competition)                  as competition,
    any_value(match_dt)                     as match_dt,
    any_value(match_year)                   as match_year,
    any_value(season)                       as season,
    any_value(venue_country)                as venue_country,
    any_value(is_reduced)                   as is_reduced,
    any_value(is_no_result)                 as is_no_result,
    any_value(balls_per_over)               as balls_per_over,
    any_value(batting_team)                 as batting_team,
    any_value(bowling_team)                 as bowling_team,
    any_value(batting_team_is_full_member)  as batting_team_is_full_member,
    any_value(bowling_team_is_full_member)  as bowling_team_is_full_member
from {{ ref('int_deliveries_enriched') }}
group by 1, 2
