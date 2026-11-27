{# Rule B6: 22 balls -> '3.4' (3 overs + 4 balls), never a decimal. #}
{% macro balls_to_overs(balls, bpo=6) %}
    case when {{ balls }} is not null then
        concat(floor({{ balls }} / {{ bpo }})::int, '.', ({{ balls }} % {{ bpo }})::int)
    end
{% endmacro %}
