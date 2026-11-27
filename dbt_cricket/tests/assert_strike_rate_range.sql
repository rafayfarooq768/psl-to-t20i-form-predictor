-- Sanity: career strike rate between 0 and 400 for anyone with 30+ balls faced.
select player_id, player_name, competition, opposition, balls_faced, sr
from {{ ref('fct_player_comp_stats') }}
where balls_faced >= 30
  and (sr < 0 or sr > 400)
