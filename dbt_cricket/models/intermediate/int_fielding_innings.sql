-- One row per fielder per innings (F1-F6). Substitute catches are kept separate (F5).
-- Unregistered substitutes have no player ID and are dropped here (E23/E24).
select
    f.match_id,
    f.innings,
    f.fielder_id                                                                    as player_id,
    any_value(c.competition)                                                        as competition,
    any_value(c.match_dt)                                                           as match_dt,
    any_value(c.match_year)                                                         as match_year,
    any_value(c.bowling_team)                                                       as team,
    sum((f.kind in ('caught', 'caught and bowled') and not f.is_substitute)::int)   as catches,
    sum((f.kind = 'stumped' and not f.is_substitute)::int)                          as stumpings,
    sum((f.kind = 'run out' and not f.is_substitute)::int)                          as run_out_involvements,
    sum((f.kind = 'caught' and f.is_substitute)::int)                               as sub_catches,
    sum((f.kind = 'stumped')::int) > 0                                              as inferred_keeper   -- F6
from {{ ref('stg_fielders') }} f
join {{ ref('int_innings_context') }} c using (match_id, innings)
where f.fielder_id is not null
group by 1, 2, 3
