-- W9: re-derive the free-hit flag a second, independent way and compare.
-- Reference: find the closest earlier non-wide delivery in the innings (ASOF join);
-- the ball is a free hit if that delivery was a no-ball. Wides in between carry it over.
with non_wides as (
    select match_id, innings, delivery_seq, noballs
    from {{ ref('stg_deliveries') }}
    where wides = 0
)
select e.match_id, e.innings, e.delivery_seq, e.is_free_hit,
       coalesce(p.noballs > 0, false) as expected
from {{ ref('int_deliveries_enriched') }} e
asof left join non_wides p
  on p.match_id = e.match_id and p.innings = e.innings and p.delivery_seq < e.delivery_seq
where e.is_free_hit <> coalesce(p.noballs > 0, false)
