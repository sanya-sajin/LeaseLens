-- The city's official address list. One row per address (including units).

select
    trim(sam_address_id)                        as sam_address_id,
    trim(full_address)                          as full_address,
    street_number(street_number)                as street_number,
    norm_street(full_street_name)               as street_norm,
    nullif(trim(unit), '')                      as unit,
    zip5(zip_code)                              as zip5,
    nullif(trim(mailing_neighborhood), '')      as neighborhood,
    lpad(nullif(trim(parcel), ''), 10, '0')     as parcel_id
from {{ source('raw', 'sam_addresses') }}
where nullif(trim(sam_address_id), '') is not null
