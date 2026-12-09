-- Lookup table: address key -> lot.
--
-- Boston has duplicate street names in different neighborhoods (there are
-- several Washington Streets), so "123 WASHINGTON ST" alone can be ambiguous.
-- We build two keys:
--   street+zip : number + street + ZIP   (precise)
--   street     : number + street         (used only when it maps to ONE lot)
-- n_lots > 1 means the key is ambiguous and matching models must skip it.
--
-- home_lot_id (decision #10): when a street+zip key is ambiguous, it is often
-- a building plus a side lot (empty land, parking) that SAM files under the
-- same address. The "home" lot is the one whose OWN assessment record carries
-- this exact address. If exactly one lot qualifies, matching may use it.

with idx as (
    select distinct street_number, street_norm, zip5, lot_id
    from {{ ref('int_address_index') }}
),

home as (
    -- addresses printed on the lot's own tax record
    select distinct street_number, street_norm, zip5, lot_id
    from {{ ref('int_address_index') }}
    where source = 'assessment'
)

select
    'street+zip'                as key_type,
    i.street_number,
    i.street_norm,
    i.zip5,
    min(i.lot_id)               as lot_id,
    count(distinct i.lot_id)    as n_lots,
    case when count(distinct h.lot_id) = 1 then min(h.lot_id) end as home_lot_id
from idx i
left join home h
    on  h.lot_id = i.lot_id
    and h.street_number = i.street_number
    and h.street_norm = i.street_norm
    and h.zip5 = i.zip5
where i.zip5 is not null
group by all

union all

select
    'street'                    as key_type,
    street_number,
    street_norm,
    null                        as zip5,
    min(lot_id)                 as lot_id,
    count(distinct lot_id)      as n_lots,
    null                        as home_lot_id
from idx
group by street_number, street_norm
