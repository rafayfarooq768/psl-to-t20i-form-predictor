-- M1: super-over balls never reach the stats tables.
select e.match_id, e.innings, e.delivery_seq
from {{ ref('int_deliveries_enriched') }} e
join {{ ref('stg_innings') }} i using (match_id, innings)
where i.is_super_over
