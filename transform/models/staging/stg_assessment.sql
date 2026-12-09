-- One row per parcel, typed and cleaned.
-- "lot_id" groups everything on one piece of land: for a condo building that's
-- the condo main parcel (all units share it); otherwise it's the parcel itself.

with src as (
    select * from {{ source('raw', 'assessment') }}
)

select
    lpad(trim(pid), 10, '0')                                        as pid,
    lpad(coalesce(nullif(trim(gis_id), ''), trim(pid)), 10, '0')    as lot_id,
    nullif(trim(cm_id), '')                                         as condo_main_pid,
    upper(trim(lu))                                                 as land_use,
    nullif(trim(lu_desc), '')                                       as land_use_desc,
    upper(trim(lu)) = 'CM'                                          as is_condo_main,
    upper(trim(lu)) = 'CD'                                          as is_condo_unit,

    -- address of the property
    street_number(st_num)                                           as street_number,
    norm_street(st_name)                                            as street_norm,
    nullif(trim(unit_num), '')                                      as unit,
    zip5(zip_code)                                                  as zip5,
    concat_ws(' ', nullif(trim(st_num), ''), title_case(trim(st_name)),
              case when nullif(trim(unit_num), '') is not null then '#' || trim(unit_num) end)
                                                                    as display_address,

    -- owner, and where the tax bill is mailed (the key to linking LLCs)
    nullif(nullif(trim(_owner), ''), 'None')                        as owner_name,
    norm_owner(_owner)                                              as owner_norm,
    coalesce(is_entity(_owner), false)                              as owner_is_entity,
    norm_text(mail_street_address)                                  as mail_street_norm,
    norm_text(mail_city)                                            as mail_city,
    upper(trim(mail_state))                                         as mail_state,
    zip5(mail_zip_code)                                             as mail_zip5,
    upper(trim(own_occ)) = 'Y'                                      as owner_occupied,

    -- building facts
    try_cast(nullif(trim(res_units), '') as integer)                as res_units,
    try_cast(nullif(trim(total_value), '') as double)               as total_value,
    nullif(try_cast(nullif(trim(yr_built), '') as integer), 0)      as year_built,
    nullif(try_cast(nullif(trim(yr_remodel), '') as integer), 0)    as year_remodeled
from src
where nullif(trim(pid), '') is not null
