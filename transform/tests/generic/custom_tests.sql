{#
  Custom data tests. A dbt test is just a query that returns the rows that
  break a rule: zero rows = pass.
#}

{# Fails if more than max_share of rows have column = value.
   Used to alert when address matching gets worse (e.g., the city changes a format). #}
{% test min_share_matching(model, column_name, value, max_share) %}
with stats as (
    select
        count(*) filter (where {{ column_name }} = '{{ value }}') * 1.0 / nullif(count(*), 0) as share
    from {{ model }}
)
select * from stats where share > {{ max_share }}
{% endtest %}

{# Unique combination of columns, treating NULLs as equal. (A tiny stand-in
   for dbt_utils.unique_combination_of_columns so we need no packages.) #}
{% test dbt_utils_free_unique_combination(model, columns) %}
select {{ columns | join(', ') }}, count(*) as n
from {{ model }}
group by {{ columns | join(', ') }}
having count(*) > 1
{% endtest %}

{# Values must fall between low and high (NULLs allowed). #}
{% test dbt_utils_free_between(model, column_name, low, high) %}
select * from {{ model }}
where {{ column_name }} < {{ low }} or {{ column_name }} > {{ high }}
{% endtest %}
