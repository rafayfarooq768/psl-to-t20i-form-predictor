-- BW9: in a full (not reduced) T20 innings no bowler bowls more than a fifth of the overs.
{{ config(severity = 'warn') }}
select b.match_id, b.innings, b.player_id, b.balls_bowled, b.overs_touched, m.scheduled_overs
from {{ ref('int_bowling_innings') }} b
join {{ ref('stg_matches') }} m using (match_id)
where not b.is_reduced
  and b.overs_touched > ceil(m.scheduled_overs / 5.0)
  and not exists (
      select 1 from {{ ref('known_source_issues') }} k
      where k.test_name = 'assert_bowler_over_limit'
        and k.match_id = b.match_id and k.innings = b.innings)
