-- One row per player who played in the PSL, with PSL, T20I (all opposition) and T20I (full members
-- only) side by side. Qualified = at least 200 balls faced (batters) or bowled (bowlers) in BOTH.
{% set min_balls = 200 %}
{% set sides = [('psl', 'psl', 'all'), ('t20i', 't20i', 'all'), ('t20i_fm', 't20i', 'full_members')] %}

with
{% for prefix, comp, opp in sides %}
{{ prefix }} as (
    select
        s.player_id,
        s.bat_innings        as {{ prefix }}_bat_innings,
        s.runs               as {{ prefix }}_runs,
        s.balls_faced        as {{ prefix }}_balls_faced,
        s.batting_avg        as {{ prefix }}_batting_avg,
        s.sr                 as {{ prefix }}_sr,
        s.boundary_pct       as {{ prefix }}_boundary_pct,
        s.dot_pct_faced      as {{ prefix }}_dot_pct_faced,
        s.balls_per_boundary as {{ prefix }}_balls_per_boundary,
        s.balls_bowled       as {{ prefix }}_balls_bowled,
        s.wickets            as {{ prefix }}_wickets,
        s.economy            as {{ prefix }}_economy,
        s.bowling_avg        as {{ prefix }}_bowling_avg,
        s.bowling_sr         as {{ prefix }}_bowling_sr,
        s.dot_pct_bowled     as {{ prefix }}_dot_pct_bowled,
        s.extras_per_100     as {{ prefix }}_extras_per_100,
        i.raa_per_100        as {{ prefix }}_raa_per_100,
        i.runs_saved_per_24  as {{ prefix }}_runs_saved_per_24
    from {{ ref('fct_player_comp_stats') }} s
    left join {{ ref('mart_player_impact') }} i
           on i.player_id = s.player_id and i.competition = s.competition
          and i.opposition = s.opposition and i.phase = 'all'
    where s.competition = '{{ comp }}' and s.opposition = '{{ opp }}'
),
{% endfor %}

joined as (
    select
        p.player_id, p.player_name, p.t20i_team, p.is_pakistani, p.psl_matches, p.t20i_matches,
        p.psl_first_match, p.t20i_first_match,
        psl.* exclude (player_id),
        t20i.* exclude (player_id),
        t20i_fm.* exclude (player_id)
    from psl
    join {{ ref('dim_player') }} p using (player_id)
    left join t20i using (player_id)
    left join t20i_fm using (player_id)
)

select
    *,
    coalesce(psl_balls_faced, 0) >= {{ min_balls }}
        and coalesce(t20i_balls_faced, 0) >= {{ min_balls }}         as qualified_batter,
    coalesce(psl_balls_bowled, 0) >= {{ min_balls }}
        and coalesce(t20i_balls_bowled, 0) >= {{ min_balls }}        as qualified_bowler,
    is_pakistani                                                     as is_pakistan
from joined
