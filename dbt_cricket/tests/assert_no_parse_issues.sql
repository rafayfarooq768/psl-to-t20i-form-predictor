-- E37/E49: names missing from the registry or files that failed to parse.
{{ config(severity = 'warn') }}
select * from {{ source('raw', 'parse_issues') }}
