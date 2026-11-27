-- Era- and phase-adjusted impact, per player x competition x opposition x phase ('all' = every phase).
--   Batting: RAA/100 = runs above an average batter on the same kind of balls, per 100 balls faced.
--   Bowling: runs saved per 24 balls = (expected runs conceded - actual) per 24 legal balls.
{% set oppositions = ['all', 'full_members'] %}

with d as (
    select d.*, b.bat_runs_per_ball, b.conceded_per_ball
    from {{ ref('int_deliveries_enriched') }} d
    join {{ ref('fct_league_baselines') }} b using (competition, match_year, phase)
),

{% for opp in oppositions %}
bat_{{ opp }} as (
    select batter_id as player_id, competition, '{{ opp }}' as opposition,
           coalesce(phase, 'all') as phase,
           sum(is_ball_faced::int)                                              as balls_faced,
           sum(case when is_ball_faced then runs_batter - bat_runs_per_ball end) as runs_above_avg
    from d
    {% if opp == 'full_members' %}where competition = 't20i' and bowling_team_is_full_member{% endif %}
    group by grouping sets ((batter_id, competition), (batter_id, competition, phase))
),

bowl_{{ opp }} as (
    select bowler_id as player_id, competition, '{{ opp }}' as opposition,
           coalesce(phase, 'all') as phase,
           sum(is_legal_ball::int)                                              as balls_bowled,
           sum(case when is_legal_ball then conceded_per_ball else 0 end)
               - sum(runs_conceded)                                              as runs_saved
    from d
    {% if opp == 'full_members' %}where competition = 't20i' and batting_team_is_full_member{% endif %}
    group by grouping sets ((bowler_id, competition), (bowler_id, competition, phase))
),
{% endfor %}

bat as (
    {% for opp in oppositions %}select * from bat_{{ opp }}{% if not loop.last %} union all {% endif %}{% endfor %}
),

bowl as (
    {% for opp in oppositions %}select * from bowl_{{ opp }}{% if not loop.last %} union all {% endif %}{% endfor %}
)

select
    coalesce(b.player_id, w.player_id)       as player_id,
    coalesce(b.competition, w.competition)   as competition,
    coalesce(b.opposition, w.opposition)     as opposition,
    coalesce(b.phase, w.phase)               as phase,
    b.balls_faced,
    round(b.runs_above_avg, 2)                                         as runs_above_avg,
    round(100.0 * b.runs_above_avg / nullif(b.balls_faced, 0), 2)      as raa_per_100,
    w.balls_bowled,
    round(w.runs_saved, 2)                                             as runs_saved,
    round(24.0 * w.runs_saved / nullif(w.balls_bowled, 0), 2)          as runs_saved_per_24
from bat b
full outer join bowl w
  on w.player_id = b.player_id and w.competition = b.competition
 and w.opposition = b.opposition and w.phase = b.phase
