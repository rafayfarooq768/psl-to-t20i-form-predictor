-- BT3: batting position is 1-11; 12 is fine when a substitute (e.g. concussion) also batted.
{{ config(severity = 'warn') }}
with subs as (
    select distinct match_id from {{ source('raw', 'replacements') }} where rep_type = 'match'
)
select b.match_id, b.innings, b.player_id, b.batting_position
from {{ ref('int_batting_innings') }} b
left join subs s using (match_id)
where b.batting_position > 12
   or (b.batting_position = 12 and s.match_id is null)
