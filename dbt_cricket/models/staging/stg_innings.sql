-- One row per innings (super overs included, flagged), with team total incl. penalty runs (R10).
with i as (
    select * from {{ source('raw', 'innings') }}
),

runs as (
    select
        match_id,
        innings,
        sum(runs_total)                                              as runs_from_deliveries,
        sum(case when wides = 0 and noballs = 0 then 1 else 0 end)   as legal_balls,
        count(*)                                                     as deliveries
    from {{ source('raw', 'deliveries') }}
    group by 1, 2
),

wk as (
    select match_id, innings,
           count(*) filter (where kind not in ('retired hurt', 'retired not out')) as wickets_fallen
    from {{ source('raw', 'wickets') }}
    group by 1, 2
)

select
    i.*,
    coalesce(a.canonical_name, i.batting_team_raw)                          as batting_team,
    coalesce(r.runs_from_deliveries, 0) + i.penalty_pre + i.penalty_post    as total_runs,    -- R10
    coalesce(r.legal_balls, 0)                                              as legal_balls,
    coalesce(r.deliveries, 0)                                               as deliveries,
    coalesce(wk.wickets_fallen, 0)                                          as wickets_fallen
from i
left join runs r using (match_id, innings)
left join wk using (match_id, innings)
left join {{ ref('team_aliases') }} a on a.raw_name = i.batting_team_raw
