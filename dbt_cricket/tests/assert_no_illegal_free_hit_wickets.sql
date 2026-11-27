-- W9: on a free hit the striker can't be out bowled, caught, lbw, stumped or hit wicket.
-- Before 2015-10-01 only front-foot no-balls gave a free hit in T20Is, so the test starts then.
select e.match_id, e.innings, e.delivery_seq, e.match_dt, w.kind, w.player_out
from {{ ref('int_deliveries_enriched') }} e
join {{ ref('stg_wickets') }} w using (match_id, innings, delivery_seq)
where e.is_free_hit
  and w.is_bowler_wicket
  and e.match_dt >= date '2015-10-01'
