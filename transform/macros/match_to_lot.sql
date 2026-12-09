{#
  Shared address-matching logic for any table with street_number,
  street_norm and zip5 columns. Adds lot_id and match_method.

  Order of preference:
    1. sam_id      the record already carries the city's address id (exact)
    2. street+zip  number + street + ZIP is unique
    3. home_address number + street + ZIP points to several lots, but exactly
                   one of them has this address on its own tax record
                   (decision #10)
    4. street      number + street is unique citywide
    otherwise      'unmatched' (kept, so we can measure and improve the match rate)
#}
{% macro match_to_lot(relation, has_sam_id=false) %}
select
    r.*,
    coalesce(
        {% if has_sam_id %}sam.lot_id,{% endif %}
        k_zip.lot_id,
        k_home.home_lot_id,
        k_street.lot_id
    ) as lot_id,
    case
        {% if has_sam_id %}when sam.lot_id is not null then 'sam_id'{% endif %}
        when k_zip.lot_id is not null then 'street+zip'
        when k_home.home_lot_id is not null then 'home_address'
        when k_street.lot_id is not null then 'street'
        else 'unmatched'
    end as match_method
from {{ relation }} r
{% if has_sam_id %}
left join (
    select sam_address_id, any_value(lot_id) as lot_id
    from {{ ref('int_address_index') }}
    where source = 'sam'
    group by sam_address_id
) sam on sam.sam_address_id = r.sam_id
{% endif %}
left join {{ ref('int_address_keys') }} k_zip
    on  k_zip.key_type = 'street+zip' and k_zip.n_lots = 1
    and k_zip.street_number = r.street_number
    and k_zip.street_norm = r.street_norm
    and k_zip.zip5 = r.zip5
left join {{ ref('int_address_keys') }} k_home
    on  k_home.key_type = 'street+zip' and k_home.n_lots > 1
    and k_home.home_lot_id is not null
    and k_home.street_number = r.street_number
    and k_home.street_norm = r.street_norm
    and k_home.zip5 = r.zip5
left join {{ ref('int_address_keys') }} k_street
    on  k_street.key_type = 'street' and k_street.n_lots = 1
    and k_street.street_number = r.street_number
    and k_street.street_norm = r.street_norm
{% endmacro %}
