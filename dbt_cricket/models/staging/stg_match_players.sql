-- One row per player per match (the team sheet), with corrected player IDs (E53).
select
    mp.* replace (
        {{ remap_player('mp', 'player_id') }} as player_id,
        coalesce(m.new_player_name, mp.player_name) as player_name
    ),
    m.new_cricinfo_id
from {{ source('raw', 'match_players') }} mp
left join {{ ref('stg_player_id_map') }} m
  on m.match_id = mp.match_id and m.player_id = mp.player_id
