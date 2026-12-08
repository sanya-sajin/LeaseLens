-- A single timeline of everything on record for each building.

select
    lot_id,
    issued_at                       as event_at,
    'Violation'                     as source,
    category,
    description                     as detail,
    status,
    case_no                         as record_id
from {{ ref('int_violations_matched') }}
where lot_id is not null

union all

select
    lot_id,
    opened_at                       as event_at,
    '311 request'                   as source,
    category,
    coalesce(title, request_type)   as detail,
    status,
    case_id                         as record_id
from {{ ref('int_service_requests_matched') }}
where lot_id is not null
