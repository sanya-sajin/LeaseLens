-- Parcel-level ownership, for "who owns my unit" and "what else do they own".

select
    p.pid,
    p.lot_id,
    p.display_address,
    p.unit,
    p.land_use_desc,
    p.is_condo_unit,
    p.res_units,
    p.owner_occupied,
    p.year_built,
    p.total_value,
    n.owner_name,
    n.owner_is_entity,
    n.network_id,
    n.mailing_address_is_hub
from {{ ref('stg_assessment') }} p
left join {{ ref('int_owner_networks') }} n using (pid)
where not p.is_condo_main
