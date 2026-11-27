-- M8: if the chasing side won by wickets, it reached the target.
with i2 as (
    select match_id, total_runs, target_runs
    from {{ ref('stg_innings') }}
    where innings = 2 and not is_super_over and target_runs is not null
)
select m.match_id, i2.total_runs, i2.target_runs, m.win_by_wickets
from {{ ref('stg_matches') }} m
join i2 using (match_id)
where m.win_by_wickets is not null
  and i2.total_runs < i2.target_runs
