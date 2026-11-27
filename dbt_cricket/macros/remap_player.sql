{#- Corrected player ID for a raw player-ID column (see stg_player_id_map / E53).
    Usage: {{ remap_player('d', 'batter_id') }} where d is the alias of a table with match_id. -#}
{% macro remap_player(alias, col) -%}
coalesce(
    (select m.new_player_id from {{ ref('stg_player_id_map') }} m
     where m.match_id = {{ alias }}.match_id and m.player_id = {{ alias }}.{{ col }}),
    {{ alias }}.{{ col }})
{%- endmacro %}
