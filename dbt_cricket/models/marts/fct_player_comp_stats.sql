-- Career line per player x competition x opposition, in the shape of an ESPNcricinfo profile.
-- opposition = 'all' | 'full_members' (T20I only: matches against the 12 ICC full members, E42).
{% set oppositions = ['all', 'full_members'] %}

with
{% for opp in oppositions %}
bat_{{ opp }} as (
    select player_id, competition, '{{ opp }}' as opposition,
           count(distinct match_id)                         as bat_matches,
           count(*)                                         as bat_innings,
           sum(is_not_out::int)                             as not_outs,
           sum(runs)                                        as runs,
           sum(balls_faced)                                 as balls_faced,
           max(runs)                                        as highest_score,
           arg_max(is_not_out, runs * 2 + is_not_out::int)  as hs_not_out,          -- ties: prefer not out
           sum(is_out::int)                                 as dismissals,
           sum(fours)                                       as fours,
           sum(sixes)                                       as sixes,
           sum(dots_faced)                                  as dots_faced,
           sum(is_fifty::int)                               as fifties,
           sum(is_hundred::int)                             as hundreds,
           sum(is_duck::int)                                as ducks
    from {{ ref('int_batting_innings') }}
    {% if opp == 'full_members' %}where competition = 't20i' and opp_is_full_member{% endif %}
    group by all
),

bowl_{{ opp }} as (
    select player_id, competition, '{{ opp }}' as opposition,
           count(distinct match_id)                         as bowl_matches,
           count(*)                                         as bowl_innings,
           sum(balls_bowled)                                as balls_bowled,
           sum(runs_conceded)                               as runs_conceded,
           sum(wickets)                                     as wickets,
           sum(maidens)                                     as maidens,
           sum(dots_bowled)                                 as dots_bowled,
           sum(boundaries_conceded)                         as boundaries_conceded,
           sum(wides_bowled)                                as wides_bowled,
           sum(noballs_bowled)                              as noballs_bowled,
           sum(is_4w::int)                                  as four_w,
           sum(is_5w::int)                                  as five_w,
           arg_max(concat(wickets, '/', runs_conceded),
                   wickets * 10000 - runs_conceded)         as best_figures          -- BW7
    from {{ ref('int_bowling_innings') }}
    {% if opp == 'full_members' %}where competition = 't20i' and opp_is_full_member{% endif %}
    group by all
),
{% endfor %}

bat as (
    {% for opp in oppositions %}select * from bat_{{ opp }}{% if not loop.last %} union all {% endif %}{% endfor %}
),

bowl as (
    {% for opp in oppositions %}select * from bowl_{{ opp }}{% if not loop.last %} union all {% endif %}{% endfor %}
),

field as (
    select player_id, competition,
           sum(catches) as catches, sum(stumpings) as stumpings,
           sum(run_out_involvements) as run_outs, sum(sub_catches) as sub_catches
    from {{ ref('int_fielding_innings') }}
    group by all
),

keys as (
    select player_id, competition, opposition from bat
    union
    select player_id, competition, opposition from bowl
)

select
    k.player_id,
    p.player_name,
    k.competition,
    k.opposition,
    -- batting
    b.bat_matches, b.bat_innings, b.not_outs, b.runs, b.balls_faced, b.highest_score,
    concat(b.highest_score, case when b.hs_not_out then '*' else '' end)      as hs_display,       -- BT10
    b.dismissals, b.fours, b.sixes, b.dots_faced, b.fifties, b.hundreds, b.ducks,
    round(1.0 * b.runs / nullif(b.dismissals, 0), 2)                          as batting_avg,      -- BT6
    round(100.0 * b.runs / nullif(b.balls_faced, 0), 2)                       as sr,               -- BT7
    round(100.0 * (b.fours + b.sixes) / nullif(b.balls_faced, 0), 2)          as boundary_pct,
    round(100.0 * b.dots_faced / nullif(b.balls_faced, 0), 2)                 as dot_pct_faced,
    round(1.0 * b.balls_faced / nullif(b.fours + b.sixes, 0), 2)              as balls_per_boundary,
    -- bowling
    w.bowl_matches, w.bowl_innings, w.balls_bowled,
    {{ balls_to_overs('w.balls_bowled') }}                                    as overs_display,    -- B6
    w.runs_conceded, w.wickets, w.maidens, w.dots_bowled, w.boundaries_conceded,
    w.wides_bowled, w.noballs_bowled, w.four_w, w.five_w, w.best_figures,
    round(6.0 * w.runs_conceded / nullif(w.balls_bowled, 0), 2)               as economy,          -- BW2
    round(1.0 * w.runs_conceded / nullif(w.wickets, 0), 2)                    as bowling_avg,      -- BW3
    round(1.0 * w.balls_bowled / nullif(w.wickets, 0), 2)                     as bowling_sr,
    round(100.0 * w.dots_bowled / nullif(w.balls_bowled, 0), 2)               as dot_pct_bowled,
    round(100.0 * (w.wides_bowled + w.noballs_bowled)
          / nullif(w.balls_bowled, 0), 2)                                     as extras_per_100,   -- BW10
    -- fielding (all opposition only)
    case when k.opposition = 'all' then f.catches end                         as catches,
    case when k.opposition = 'all' then f.stumpings end                       as stumpings,
    case when k.opposition = 'all' then f.run_outs end                        as run_outs
from keys k
left join bat b   on b.player_id = k.player_id and b.competition = k.competition and b.opposition = k.opposition
left join bowl w  on w.player_id = k.player_id and w.competition = k.competition and w.opposition = k.opposition
left join field f on f.player_id = k.player_id and f.competition = k.competition
left join {{ ref('dim_player') }} p on p.player_id = k.player_id
