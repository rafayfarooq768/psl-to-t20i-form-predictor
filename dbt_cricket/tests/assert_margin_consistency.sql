-- R10: when a side wins by runs (no D/L), margin = first-innings total - second-innings total.
-- Known source quirks (e.g. t20i_1495657, Romania: 46 vs 45) are listed in
-- seeds/known_source_issues.csv. Warn only, so a new Cricsheet quirk doesn't stop the pipeline.
{{ config(severity = 'warn') }}
with t as (
    select match_id,
           max(case when innings = 1 then total_runs end) as inn1,
           max(case when innings = 2 then total_runs end) as inn2
    from {{ ref('stg_innings') }}
    where not is_super_over
    group by 1
)
select m.match_id, t.inn1, t.inn2, m.win_by_runs
from {{ ref('stg_matches') }} m
join t using (match_id)
where m.win_by_runs is not null and m.method is null
  and t.inn1 - t.inn2 <> m.win_by_runs
  and m.match_id not in (
      select match_id from {{ ref('known_source_issues') }}
      where test_name = 'assert_margin_consistency')
