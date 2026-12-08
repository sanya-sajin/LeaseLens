# Data sources

| Source | Analyze Boston dataset | Used for | Grain |
|---|---|---|---|
| Property assessment | `property-assessment` (newest fiscal year) | owner, owner mailing address, units, year built, land use | parcel |
| SAM addresses | `live-street-address-management-sam-addresses` | official addresses → parcel | address (incl. units) |
| Building & property violations | `building-and-property-violations1` | code violations (Inspectional Services) | violation |
| 311 service requests | `311-service-requests` (2022+) | housing complaints: heat, pests, living conditions… | request |

All four are published under the ODC Public Domain Dedication and License.

## Unverified assumptions (check on the first real run)

The column names in `config/sources.yml` (`expected_columns`) and the staging models were written from documentation and earlier versions of these files. **They haven't been checked against the live files yet.** `make check` lists any that are missing and shows what's actually available.

Things to confirm:
1. **Assessment:** does `st_name` include the suffix ("HEMENWAY ST"), or is the suffix in its own column? Does `gis_id` group condo units under one lot?
2. **SAM:** does `parcel` match the assessment `pid` or `gis_id`? (`int_address_index` tries both.)
3. **Violations:** is `sam_id` filled in? If so, matching gets more precise. Which ISD divisions are included (building vs. housing/sanitary code)?
4. **311:** the portal listed yearly files through 2024. Boston was moving to a new 311 system through mid-2026, so newer requests may be published somewhere else. Find it and add the link to `extra_urls` in `config/sources.yml`. Also: which request types are housing-related? Look at `select request_type, count(*) from stg_service_requests group by 1 order by 2 desc` and the *unmatched* list in the raw data to tune `vars.categories`.

## Known caveats
- **Reporting bias:** 311 volume reflects how willing tenants are to complain, which differs by neighborhood, language and tenure, not only by building condition.
- **Ownership lag:** owners are as of January 1 of the assessment year.
- **Address matching** never reaches 100%. `mart_data_freshness` reports the matched share, and a dbt test warns if unmatched records go above 20%.
- **Owner networks are inferences.** Check any surprising network in the state's corporations search (corp.sec.state.ma.us) before treating it as fact.

## Possible additions
- Approved building permits (recent renovations)
- The city's Problem Properties list
- Massachusetts Corporations Division (LLC managers): a free search but no bulk download, so an on-demand lookup for shortlisted buildings only
