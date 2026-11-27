-- E53: Cricsheet occasionally gives two different players the same registry ID.
-- seeds/player_id_splits.csv lists (registry ID, team) pairs that belong to someone else; this map
-- gives each affected appearance (match x player) the corrected ID. Used by every staging model
-- that carries a player ID, via the remap_player() macro.
select distinct
    mp.match_id,
    mp.player_id,
    s.new_player_id,
    s.new_player_name,
    s.new_cricinfo_id
from {{ source('raw', 'match_players') }} mp
join {{ ref('player_id_splits') }} s
  on s.player_id = mp.player_id and s.team = mp.team_raw
