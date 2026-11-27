-- E53: no appearance listed in seeds/player_id_splits.csv still carries the merged registry ID,
-- in the team sheets or in the ball-by-ball data.
with split_matches as (
    select match_id, player_id, new_player_id from {{ ref('stg_player_id_map') }}
)
select 'match_players' as tbl, mp.match_id, mp.player_id
from {{ ref('stg_match_players') }} mp
join split_matches s on s.match_id = mp.match_id and s.player_id = mp.player_id
union all
select 'deliveries', d.match_id, s.player_id
from {{ ref('stg_deliveries') }} d
join split_matches s on s.match_id = d.match_id
 and s.player_id in (d.batter_id, d.non_striker_id, d.bowler_id)
