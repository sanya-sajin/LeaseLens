-- Lookup table: address key -> lot.
--
-- Boston has duplicate street names in different neighborhoods (there are
-- several Washington Streets), so "123 WASHINGTON ST" alone can be ambiguous.
-- We build two keys:
--   street+zip : number + street + ZIP   (precise)
--   street     : number + street         (used only when it maps to ONE lot)
-- n_lots > 1 means the key is ambiguous and matching models must skip it.

with idx as (
    select distinct street_number, street_norm, zip5, lot_id
    from {{ ref('int_address_index') }}
)

select
    'street+zip'                as key_type,
    street_number,
    street_norm,
    zip5,
    min(lot_id)                 as lot_id,
    count(distinct lot_id)      as n_lots
from idx
where zip5 is not null
group by all

union all

select
    'street'                    as key_type,
    street_number,
    street_norm,
    null                        as zip5,
    min(lot_id)                 as lot_id,
    count(distinct lot_id)      as n_lots
from idx
group by street_number, street_norm
