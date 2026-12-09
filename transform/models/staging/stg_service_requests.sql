-- 311 requests, filtered to housing-related types.
-- The address lives in one text field ("45 Hemenway St"), so we split the
-- house number from the street. Intersections can't be tied to one building
-- and are dropped.

with typed as (
    select
        trim(case_enquiry_id)                                       as case_id,
        try_cast(nullif(trim(open_dt), '') as timestamp)            as opened_at,
        try_cast(nullif(trim(closed_dt), '') as timestamp)          as closed_at,
        title_case(trim(case_status))                                  as status,
        coalesce(nullif(trim(_type), ''), nullif(trim(case_title), '')) as request_type,
        nullif(trim(case_title), '')                                as title,
        categorize(concat_ws(' ', _type, case_title))               as category,
        trim(location_street_name)                                  as raw_street,
        zip5(location_zipcode)                                      as zip5,
        nullif(trim(neighborhood), '')                              as neighborhood
    from {{ source('raw', 'service_requests') }}
    where nullif(trim(case_enquiry_id), '') is not null
)

select
    case_id,
    opened_at,
    closed_at,
    status,
    request_type,
    title,
    category,
    street_number(raw_street)                                       as street_number,
    norm_street(regexp_replace(raw_street, '^\s*\d+[A-Za-z]?(-\d+[A-Za-z]?)?\s+', '')) as street_norm,
    zip5,
    neighborhood
from typed
where category is not null
  and raw_street not ilike 'INTERSECTION%'
