-- Singular test (a one-off rule, not a reusable one).
-- On the SAMPLE data, the five planted Sunrise entities share one PO box and
-- must end up in one network. On real data this test is skipped.
{{ config(enabled = env_var('LEASELENS_DATA_DIR', '../data').endswith('data_sample')) }}

select count(distinct network_id) as n_networks
from {{ ref('int_owner_networks') }}
where owner_name in ('SUNRISE 41 HEMENWAY LLC', 'SUNRISE HOLDINGS LLC',
                     'CALUMET STREET REALTY TRUST', 'PKR HILL PROPERTIES LLC',
                     'SUNRISE HOLDINGS L.L.C.')
having count(distinct network_id) <> 1
