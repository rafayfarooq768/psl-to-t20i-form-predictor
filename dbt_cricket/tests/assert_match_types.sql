-- M10 / E48: PSL = club/T20/male, T20I = international/T20/male. Catches a wrong file mixed in.
select match_id, competition, team_type, match_type, gender
from {{ ref('stg_matches') }}
where gender <> 'male'
   or match_type <> 'T20'
   or (competition = 'psl'  and team_type <> 'club')
   or (competition = 't20i' and team_type <> 'international')
