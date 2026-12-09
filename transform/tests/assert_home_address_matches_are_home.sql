-- Guards decision #10. A record matched by 'home_address' must land on a lot
-- whose own assessment record carries the record's exact address
-- (number + street + ZIP). Returns the rows that break that rule.

with matched as (
    select 'violation' as source, case_no as record_id, street_number, street_norm, zip5, lot_id
    from {{ ref('int_violations_matched') }}
    where match_method = 'home_address'
    union all
    select '311', case_id, street_number, street_norm, zip5, lot_id
    from {{ ref('int_service_requests_matched') }}
    where match_method = 'home_address'
)

select m.*
from matched m
where not exists (
    select 1
    from {{ ref('int_address_index') }} i
    where i.source = 'assessment'
      and i.lot_id = m.lot_id
      and i.street_number = m.street_number
      and i.street_norm = m.street_norm
      and i.zip5 = m.zip5
)
