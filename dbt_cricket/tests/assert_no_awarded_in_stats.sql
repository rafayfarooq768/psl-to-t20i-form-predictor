-- M5: awarded matches never reach the stats tables.
select e.match_id, e.innings, e.delivery_seq
from {{ ref('int_deliveries_enriched') }} e
join {{ ref('stg_matches') }} m using (match_id)
where m.is_awarded
