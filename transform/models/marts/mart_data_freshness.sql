-- How current each source is, and how much of it we could tie to a building.
-- The app shows this so nobody mistakes "no complaints since 2024" for
-- "no problems" when the feed simply stops.

select
    'Violations'                                                    as source,
    count(*)                                                        as records,
    avg(case when match_method <> 'unmatched' then 1 else 0 end)    as matched_share,
    min(issued_at)                                                  as earliest,
    max(issued_at)                                                  as latest
from {{ ref('int_violations_matched') }}

union all

select
    '311 requests (housing)',
    count(*),
    avg(case when match_method <> 'unmatched' then 1 else 0 end),
    min(opened_at),
    max(opened_at)
from {{ ref('int_service_requests_matched') }}
