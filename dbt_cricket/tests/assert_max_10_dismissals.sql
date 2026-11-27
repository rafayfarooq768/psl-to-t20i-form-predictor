-- W10: an innings can't have more than 10 dismissals (retired hurt / not out don't count).
select match_id, innings, count(*) as dismissals
from {{ ref('stg_wickets') }}
where is_dismissal
group by 1, 2
having count(*) > 10
