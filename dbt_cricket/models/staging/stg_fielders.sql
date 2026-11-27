-- One row per fielder credited on a wicket (F1, F3-F5), plus the bowler for caught and bowled (F2).
select
    f.match_id, f.innings, f.delivery_seq, f.wicket_no_on_ball, f.kind,
    {{ remap_player('f', 'fielder_id') }} as fielder_id, f.fielder_name, f.is_substitute     -- E53
from {{ source('raw', 'fielders') }} f

union all

select
    w.match_id, w.innings, w.delivery_seq, w.wicket_no_on_ball, w.kind,
    {{ remap_player('w', 'bowler_id') }} as fielder_id, null as fielder_name, false as is_substitute
from {{ source('raw', 'wickets') }} w
where w.kind = 'caught and bowled'
  and not exists (                       -- never double-count if a source file lists the bowler
      select 1 from {{ source('raw', 'fielders') }} f
      where f.match_id = w.match_id and f.innings = w.innings
        and f.delivery_seq = w.delivery_seq and f.wicket_no_on_ball = w.wicket_no_on_ball
  )
