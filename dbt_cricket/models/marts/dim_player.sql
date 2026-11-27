-- One row per player (Cricsheet registry ID). Name = name used in their most recent match.
-- t20i_team = the T20I team they played most for (null for uncapped players).
-- nationality = seeds/player_nationality.csv for uncapped players (hand-labelled), else t20i_team.
with apps as (
    select
        mp.player_id,
        mp.player_name,
        coalesce(ta.canonical_name, mp.team_raw)   as team,
        m.competition,
        m.match_id,
        m.match_dt
    from {{ source('raw', 'match_players') }} mp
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
    any_value(p.key_cricinfo)                                                  as cricinfo_id,
    mode(a.team) filter (where a.competition = 't20i' and a.team <> 'ICC World XI') as t20i_team,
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
         when n.nationality is not null then 'seed' end                        as nationality_source
from players pl
left join {{ ref('player_nationality') }} n using (player_id)
