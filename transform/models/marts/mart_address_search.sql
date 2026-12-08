-- What the app searches when someone pastes an address.
-- One row per distinct address (unit-level where known), with the lot and,
-- for condo units, the unit's own parcel (so we can show the unit's owner).

with idx as (
    select distinct
        display_address, street_number, street_norm, unit, zip5, lot_id, neighborhood
    from {{ ref('int_address_index') }}
),

unit_parcels as (
    select lot_id, unit, any_value(pid) as pid
    from {{ ref('stg_assessment') }}
    where is_condo_unit and unit is not null
    group by all
)

select
    i.display_address,
    i.street_number,
    i.street_norm,
    i.unit,
    i.zip5,
    i.lot_id,
    coalesce(i.neighborhood, l.neighborhood)    as neighborhood,
    up.pid                                      as unit_pid,
    -- the text fuzzy search compares against
    concat_ws(' ', i.street_number, i.street_norm) as search_key
from idx i
left join unit_parcels up on up.lot_id = i.lot_id and up.unit = i.unit
left join {{ ref('mart_lots') }} l on l.lot_id = i.lot_id
qualify row_number() over (
    partition by i.street_number, i.street_norm, i.unit, i.zip5, i.lot_id
    order by length(i.display_address) desc) = 1
