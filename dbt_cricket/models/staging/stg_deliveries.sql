-- One row per delivery, with the ball-level scoring rules from PLAN.md section 6.
select
    d.* replace (                                                                     -- E53
        {{ remap_player('d', 'batter_id') }}      as batter_id,
        {{ remap_player('d', 'non_striker_id') }} as non_striker_id,
        {{ remap_player('d', 'bowler_id') }}      as bowler_id
    ),
    d.over + 1                                                 as over_number,       -- B5
    (d.wides = 0 and d.noballs = 0)                             as is_legal_ball,     -- B1
    (d.wides = 0)                                               as is_ball_faced,     -- B2
    d.runs_batter + d.wides + d.noballs                         as runs_conceded,     -- R4-R6
    (d.runs_batter = 4 and not d.non_boundary)                  as is_four,           -- R8/R9
    (d.runs_batter = 6 and not d.non_boundary)                  as is_six,
    (d.wides = 0 and d.runs_batter = 0)                         as is_dot_faced,      -- BT11
    (d.wides = 0 and d.noballs = 0
        and d.runs_batter + d.wides + d.noballs = 0)            as is_dot_bowled      -- BW6
from {{ source('raw', 'deliveries') }} d
