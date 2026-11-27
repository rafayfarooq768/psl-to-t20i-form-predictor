-- One row per wicket entry (a ball can have more than one, E12).
select
    w.* replace (                                                       -- E53
        {{ remap_player('w', 'player_out_id') }} as player_out_id,
        {{ remap_player('w', 'bowler_id') }}     as bowler_id
    ),
    w.kind in ('bowled', 'caught', 'caught and bowled', 'lbw',
               'stumped', 'hit wicket')                         as is_bowler_wicket,  -- W1/W2/W7
    w.kind not in ('retired hurt', 'retired not out')           as is_dismissal       -- W3/W4
from {{ source('raw', 'wickets') }} w
