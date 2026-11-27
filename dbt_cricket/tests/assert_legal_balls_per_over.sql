-- B4: no over has more legal balls than balls_per_over, unless the umpire miscounted
-- and Cricsheet lists that over (0-based, same as our `over`) in innings.miscounted_overs (E21).
-- Overs that were miscounted but not listed go in seeds/known_source_issues.csv.
with overs as (
    select d.match_id, d.innings, d.over, m.balls_per_over,
           sum(d.is_legal_ball::int) as legal_balls
    from {{ ref('stg_deliveries') }} d
    join {{ ref('stg_matches') }} m using (match_id)
    group by all
)
select o.*
from overs o
join {{ ref('stg_innings') }} i using (match_id, innings)
where o.legal_balls > o.balls_per_over
  and json_extract(i.miscounted_overs, '$."' || o.over || '"') is null
  and not exists (
      select 1 from {{ ref('known_source_issues') }} k
      where k.test_name = 'assert_legal_balls_per_over'
        and k.match_id = o.match_id and k.innings = o.innings)
