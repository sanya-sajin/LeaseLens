-- One row per owner network (a landlord, as best we can tell):
-- how big they are and how their buildings compare with the rest of the city.
-- Building-level issues are credited to the network that owns the building
-- (non-condo lots only; condo buildings have many owners).

with lots as (
    select * from {{ ref('mart_lots') }} where not is_condo
),

networks as (
    select
        network_id,
        any_value(network_name)                 as network_name,
        any_value(n_owner_names)                as n_owner_names,
        any_value(owner_names)                  as owner_names,
        any_value(shared_mailing_addresses)     as shared_mailing_addresses,
        count(*)                                as n_parcels,
        count(distinct lot_id)                  as n_lots_any
    from {{ ref('int_owner_networks') }}
    group by network_id
),

portfolio as (
    select
        network_id,
        count(*)                                as n_buildings,
        cast(sum(coalesce(res_units, 0)) as integer) as res_units,
        sum(violations_recent)                  as violations_recent,
        sum(violations_open)                    as violations_open,
        sum(requests_recent)                    as requests_recent,
        sum(viol_heat_recent + req_heat_recent) as heat_issues_recent,
        sum(viol_pests_recent + req_pests_recent) as pest_issues_recent,
        bool_and(owner_occupied)                as all_owner_occupied
    from lots
    where network_id is not null
    group by network_id
)

select
    n.*,
    coalesce(p.n_buildings, 0)                  as n_buildings,
    coalesce(p.res_units, 0)                    as res_units,
    coalesce(p.violations_recent, 0)            as violations_recent,
    coalesce(p.violations_open, 0)              as violations_open,
    coalesce(p.requests_recent, 0)              as requests_recent,
    coalesce(p.heat_issues_recent, 0)           as heat_issues_recent,
    coalesce(p.pest_issues_recent, 0)           as pest_issues_recent,
    coalesce(p.all_owner_occupied, false)       as all_owner_occupied,
    (coalesce(p.violations_recent, 0) + coalesce(p.requests_recent, 0)) * 10.0
        / greatest(coalesce(p.res_units, 0), 1) as issues_per_10_units,
    -- compare landlords only with other landlords that rent out 2+ units
    case when coalesce(p.res_units, 0) >= 2 and not coalesce(p.all_owner_occupied, false) then
        percent_rank() over (
            partition by coalesce(p.res_units, 0) >= 2 and not coalesce(p.all_owner_occupied, false)
            order by (coalesce(p.violations_recent, 0) + coalesce(p.requests_recent, 0)) * 1.0
                     / greatest(coalesce(p.res_units, 0), 1))
    end                                         as landlord_issue_percentile
from networks n
left join portfolio p using (network_id)
