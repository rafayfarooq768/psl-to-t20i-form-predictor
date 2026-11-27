-- R2: extras = wides + no-balls + byes + leg-byes + penalty.
select match_id, innings, delivery_seq, runs_extras, wides, noballs, byes, legbyes, penalty
from {{ ref('stg_deliveries') }}
where runs_extras <> wides + noballs + byes + legbyes + penalty
