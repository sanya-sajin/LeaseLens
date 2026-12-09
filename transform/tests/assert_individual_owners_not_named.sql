-- Decision #11: the app tables must never name a private individual.
-- Returns every place a non-public owner name would be shown (should be none).

with shown as (
    select 'mart_parcels' as tbl, owner_name as name from {{ ref('mart_parcels') }}
    union all
    select 'mart_lots', owner_name from {{ ref('mart_lots') }}
    union all
    select 'mart_owner_networks', network_name from {{ ref('mart_owner_networks') }}
    union all
    select 'mart_owner_networks.owner_names', unnest(string_split(owner_names, ' | '))
    from {{ ref('mart_owner_networks') }}
)

select tbl, name
from shown
where name is not null
  and name <> 'Individual owner'
  and not is_public_owner(name)
