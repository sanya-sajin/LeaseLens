-- Building/property violations, typed, with a normalized address and a category.
-- The street comes split in two columns ("Hemenway" + "Street"), so we glue
-- them back together before normalizing.

select
    trim(case_no)                                                   as case_no,
    try_cast(nullif(trim(status_dttm), '') as timestamp)            as issued_at,
    title_case(trim(status))                                           as status,
    upper(trim(status)) = 'OPEN'                                    as is_open,
    nullif(trim(code), '')                                          as code,
    nullif(trim(description), '')                                   as description,
    categorize(description)                                         as category,

    street_number(violation_stno)                                   as street_number,
    norm_street(concat_ws(' ', violation_street, violation_suffix)) as street_norm,
    zip5(violation_zip)                                             as zip5,
    nullif(trim(sam_id), '')                                        as sam_id
from {{ source('raw', 'violations') }}
where nullif(trim(case_no), '') is not null
