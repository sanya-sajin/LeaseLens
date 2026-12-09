-- One row per owner network (a landlord, as best we can tell):
-- how big they are and how their buildings compare with the rest of the city.
-- Building-level issues are credited to the network that owns the building
-- (non-condo lots only; condo buildings have many owners).

with lots as (
    select * from {{ ref('mart_lots') }} where not is_condo
),

-- Decision #11: only public owners (companies, business trusts,
-- institutions) are named. Names are counted per network so the most
-- common public name becomes the network's label.
names as (
    select network_id, owner_name, count(*) as n
    from {{ ref('int_owner_networks') }}
    where owner_name is not null
    group by all
),

shown as (
    select
        network_id,
        arg_max(owner_name, n) filter (where is_public_owner(owner_name))          as top_public_name,
        array_to_string(list_slice(
            list(owner_name order by n desc, owner_name) filter (where is_public_owner(owner_name)),
            1, 25), ' | ')                                                          as public_names,
        count(*) filter (where not is_public_owner(owner_name))                    as n_individual_names
    from names
    group by network_id
),

networks as (
    select
        network_id,
        any_value(n_owner_names)                as n_owner_names,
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
        bool_and(owner_occupied)                as all_owner_occupied,
        count(issue_percentile)                 as n_ranked_buildings,
        avg(issue_percentile)                   as avg_building_percentile
    from lots
    where network_id is not null
    group by network_id
)

select
    n.network_id,
    coalesce(s.top_public_name, 'Individual owner') as network_name,
    n.n_owner_names,
    coalesce(s.n_individual_names, 0)           as n_individual_names,
    s.public_names                              as owner_names,
    -- a person's tax-bill address is usually their home: only show it for
    -- networks that include a company or institution
    case when s.top_public_name is not null then n.shared_mailing_addresses end
                                                as shared_mailing_addresses,
    n.n_parcels,
    n.n_lots_any,
    coalesce(p.n_buildings, 0)                  as n_buildings,
    coalesce(p.res_units, 0)                    as res_units,
    coalesce(p.violations_recent, 0)            as violations_recent,
    coalesce(p.violations_open, 0)              as violations_open,
    coalesce(p.requests_recent, 0)              as requests_recent,
    coalesce(p.heat_issues_recent, 0)           as heat_issues_recent,
    coalesce(p.pest_issues_recent, 0)           as pest_issues_recent,
    coalesce(p.all_owner_occupied, false)       as all_owner_occupied,
    coalesce(p.n_ranked_buildings, 0)           as n_ranked_buildings,
    -- Decision #12: a landlord's score is the average of its buildings' peer
    -- percentiles (each building vs. buildings of the same type). 0.7 means
    -- "their buildings typically have more issues than 70% of comparable ones".
    -- Only for landlords that rent out 2+ ranked buildings.
    case when p.n_ranked_buildings >= 2 and not coalesce(p.all_owner_occupied, false)
         then p.avg_building_percentile
    end                                         as landlord_issue_percentile
from networks n
left join shown s using (network_id)
left join portfolio p using (network_id)
