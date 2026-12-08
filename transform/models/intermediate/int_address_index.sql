-- Every known address in the city, tied to a lot.
-- Two sources, stacked: the city's official address list (SAM) and the
-- addresses printed in the assessment file. SAM has more variants (units,
-- alternate numbers); assessment is the fallback if a SAM address can't be
-- tied to a parcel.

with parcels as (
    select pid, lot_id from {{ ref('stg_assessment') }}
),

sam as (
    select
        s.sam_address_id,
        s.full_address                              as display_address,
        s.street_number,
        s.street_norm,
        s.unit,
        s.zip5,
        s.neighborhood,
        -- SAM's parcel id may point at a unit parcel or at the lot itself
        coalesce(p.lot_id, l.lot_id)                as lot_id,
        'sam'                                       as source
    from {{ ref('stg_sam_addresses') }} s
    left join parcels p on p.pid = s.parcel_id
    left join (select distinct lot_id from parcels) l on l.lot_id = s.parcel_id
),

assessment as (
    select
        null                                        as sam_address_id,
        display_address,
        street_number,
        street_norm,
        unit,
        zip5,
        null                                        as neighborhood,
        lot_id,
        'assessment'                                as source
    from {{ ref('stg_assessment') }}
)

select * from sam where lot_id is not null
union all
select * from assessment where street_number is not null and street_norm is not null
