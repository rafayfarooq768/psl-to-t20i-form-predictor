-- R1: every delivery's total = batter runs + extras.
select match_id, innings, delivery_seq, runs_total, runs_batter, runs_extras
from {{ ref('stg_deliveries') }}
where runs_total <> runs_batter + runs_extras
