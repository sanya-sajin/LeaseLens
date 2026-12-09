-- One row per lot (building): the core of the "background check" report.
-- Counts are split by category and by recency, plus a percentile that compares
-- this building with every other residential building in the city.

{% set cats = var('categories') %}
{% set since = "current_date - interval '" ~ var('recent_years') ~ " years'" %}

with parcels as (
    select * from {{ ref('stg_assessment') }}
),

lots as (
    select
        lot_id,
        coalesce(
            any_value(display_address) filter (where is_condo_main),
            any_value(display_address) filter (where not is_condo_unit),
            any_value(regexp_replace(display_address, ' #.*$', ''))
        )                                                           as address,
        any_value(zip5)                                             as zip5,
        bool_or(is_condo_main or is_condo_unit)                     as is_condo,
        count(*) filter (where is_condo_unit)                       as n_condo_units,
        case when bool_or(is_condo_main or is_condo_unit)
             then greatest(count(*) filter (where is_condo_unit), max(res_units))
             else cast(sum(res_units) as integer) end               as res_units,
        min(year_built)                                             as year_built,
        any_value(land_use_desc) filter (where not is_condo_unit)   as land_use_desc
    from parcels
    group by lot_id
),

neighborhoods as (
    select lot_id, mode(neighborhood) as neighborhood
    from {{ ref('int_address_index') }}
    where neighborhood is not null
    group by lot_id
),

-- who controls the building. Non-condo: the owner of the (largest) parcel.
-- Condo: there is no single owner, so we report how concentrated ownership is.
ownership as (
    select
        n.lot_id,
        arg_max(n.network_id, coalesce(p.res_units, 0))             as network_id,
        display_owner(arg_max(n.owner_name, coalesce(p.res_units, 0))) as owner_name,  -- decision #11
        bool_or(p.owner_occupied)                                   as any_owner_occupied
    from {{ ref('int_owner_networks') }} n
    join parcels p using (pid)
    where not p.is_condo_unit
    group by n.lot_id
),

condo_concentration as (
    select
        lot_id,
        max(units_held) * 1.0 / sum(units_held)                     as top_network_unit_share,
        count(*)                                                    as n_unit_owner_networks
    from (
        select n.lot_id, n.network_id, count(*) as units_held
        from {{ ref('int_owner_networks') }} n
        join parcels p using (pid)
        where p.is_condo_unit
        group by all
    )
    group by lot_id
),

violations as (
    select
        lot_id,
        count(*)                                                    as violations_total,
        count(*) filter (where is_open)                             as violations_open,
        count(*) filter (where issued_at >= {{ since }})            as violations_recent,
        {%- for c in cats %}
        count(*) filter (where category = '{{ c.category }}' and issued_at >= {{ since }}) as viol_{{ c.category }}_recent,
        {%- endfor %}
        max(issued_at)                                              as last_violation_at
    from {{ ref('int_violations_matched') }}
    where lot_id is not null
    group by lot_id
),

requests as (
    select
        lot_id,
        count(*)                                                    as requests_total,
        count(*) filter (where opened_at >= {{ since }})            as requests_recent,
        {%- for c in cats %}
        count(*) filter (where category = '{{ c.category }}' and opened_at >= {{ since }}) as req_{{ c.category }}_recent,
        {%- endfor %}
        count(distinct case when category = 'heat' and month(opened_at) in (12, 1, 2)
                            then year(opened_at - interval '2 months') end)  as winters_with_heat_complaints,
        max(opened_at)                                              as last_request_at
    from {{ ref('int_service_requests_matched') }}
    where lot_id is not null
    group by lot_id
),

joined as (
    select
        l.*,
        nb.neighborhood,
        o.network_id,
        o.owner_name,
        coalesce(o.any_owner_occupied, false)                       as owner_occupied,
        cc.top_network_unit_share,
        cc.n_unit_owner_networks,
        coalesce(v.violations_total, 0)                             as violations_total,
        coalesce(v.violations_open, 0)                              as violations_open,
        coalesce(v.violations_recent, 0)                            as violations_recent,
        {%- for c in cats %}
        coalesce(v.viol_{{ c.category }}_recent, 0)                 as viol_{{ c.category }}_recent,
        coalesce(r.req_{{ c.category }}_recent, 0)                  as req_{{ c.category }}_recent,
        {%- endfor %}
        coalesce(r.requests_total, 0)                               as requests_total,
        coalesce(r.requests_recent, 0)                              as requests_recent,
        coalesce(r.winters_with_heat_complaints, 0)                 as winters_with_heat_complaints,
        v.last_violation_at,
        r.last_request_at,
        case when l.is_condo then 'Condo building'
            {%- for land_use, building_type in var('building_types').items() %}
             when l.land_use_desc = '{{ land_use }}' then '{{ building_type }}'
            {%- endfor %}
        end                                                         as building_type,
        coalesce(v.violations_recent, 0) + coalesce(r.requests_recent, 0)
                                                                    as recent_issues,
        -- only condo buildings have a real unit count (see decision #12)
        case when l.res_units > 0 then
            (coalesce(v.violations_recent, 0) + coalesce(r.requests_recent, 0)) * 1.0 / l.res_units
        end                                                         as recent_issues_per_unit
    from lots l
    left join neighborhoods nb using (lot_id)
    left join ownership o using (lot_id)
    left join condo_concentration cc using (lot_id)
    left join violations v using (lot_id)
    left join requests r using (lot_id)
),

peers as (
    select
        *,
        -- how many buildings of the same type there are to compare with
        -- (a window function: counts rows per type without collapsing them)
        case when building_type is not null then
            count(*) over (partition by building_type)
        end                                                         as peer_group_size
    from joined
)

select
    *,
    -- Decision #12: rank each building against buildings of the SAME type.
    -- 0 = fewest recent issues among its peers, 1 = most. Condo buildings
    -- have real unit counts, so they're compared per unit; other types per building.
    case when peer_group_size >= {{ var('min_peer_group') }} then
        percent_rank() over (
            partition by building_type
            order by case when building_type = 'Condo building'
                          then recent_issues_per_unit else recent_issues end)
    end                                                             as issue_percentile
from peers
