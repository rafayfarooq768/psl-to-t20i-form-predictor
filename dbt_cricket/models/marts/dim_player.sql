-- One row per player (Cricsheet registry ID). Name = name used in their most recent match.
-- t20i_team = the T20I team they played most for (null for uncapped players).
-- nationality = seeds/player_nationality.csv for uncapped players (hand-labelled), else t20i_team.
-- is_pakistani = played a T20I for Pakistan, or uncapped and labelled Pakistani. Use this, not
--   t20i_team, for Pakistan analyses: a player who later switched country (e.g. to Bahrain)
--   keeps his Pakistan history.
with apps as (
    select
        mp.player_id,
        mp.player_name,
        coalesce(ta.canonical_name, mp.team_raw)   as team,
        m.competition,
        m.match_id,
        m.match_dt,
        mp.new_cricinfo_id
    from {{ ref('stg_match_players') }} mp
    join {{ ref('stg_matches') }} m using (match_id)
    left join {{ ref('team_aliases') }} ta on ta.raw_name = mp.team_raw
    where mp.player_id is not null
      and not m.is_awarded
      and m.n_innings > 0
),

players as (
select
    a.player_id,
    arg_max(a.player_name, a.match_dt)                                         as player_name,
    any_value(p.unique_name)                                                   as unique_name,
    coalesce(any_value(a.new_cricinfo_id), any_value(p.key_cricinfo))          as cricinfo_id,
    mode(a.team) filter (where a.competition = 't20i' and a.team <> 'ICC World XI') as t20i_team,
    -- every country played for, in order of first T20I (36 players switched countries)
    string_agg(distinct a.team, ' / ' order by a.team)
        filter (where a.competition = 't20i' and a.team <> 'ICC World XI')     as t20i_teams_alpha,
    bool_or(a.competition = 't20i' and a.team = 'Pakistan')                    as played_for_pakistan,
    count(distinct a.match_id) filter (where a.competition = 'psl')            as psl_matches,
    count(distinct a.match_id) filter (where a.competition = 't20i')           as t20i_matches,
    min(a.match_dt) filter (where a.competition = 'psl')                       as psl_first_match,
    max(a.match_dt) filter (where a.competition = 'psl')                       as psl_last_match,
    min(a.match_dt) filter (where a.competition = 't20i')                      as t20i_first_match,
    max(a.match_dt) filter (where a.competition = 't20i')                      as t20i_last_match
from apps a
left join {{ source('raw', 'people') }} p on p.identifier = a.player_id
group by a.player_id
)

select
    pl.*,
    coalesce(pl.t20i_team, n.nationality)                                      as nationality,
    case when pl.t20i_team is not null then 't20i_team'
         when n.nationality is not null then 'seed' end                        as nationality_source,
    coalesce(pl.played_for_pakistan, false)
        or (pl.t20i_team is null and n.nationality = 'Pakistan')               as is_pakistani
from players pl
left join {{ ref('player_nationality') }} n using (player_id)
