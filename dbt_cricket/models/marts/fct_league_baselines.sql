-- The "average player" per competition x year x phase: the yardstick for RAA/100 and runs saved.
-- 'reduced' is kept as its own phase so reduced-match balls can still be compared like with like.
select
    competition,
    match_year,
    phase,
    sum(runs_batter)::double / nullif(sum(is_ball_faced::int), 0)              as bat_runs_per_ball,
    sum((is_four or is_six)::int)::double / nullif(sum(is_ball_faced::int), 0) as boundary_rate,
    sum(is_dot_faced::int)::double / nullif(sum(is_ball_faced::int), 0)        as dot_rate,
    sum(runs_conceded)::double / nullif(sum(is_legal_ball::int), 0)            as conceded_per_ball,
    6.0 * sum(runs_total) / nullif(sum(is_legal_ball::int), 0)                 as run_rate,
    count(*)                                                                    as deliveries
from {{ ref('int_deliveries_enriched') }}
group by all
