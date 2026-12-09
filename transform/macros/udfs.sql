{#
  SQL functions saved inside the DuckDB file (DuckDB calls them "macros").
  Defined once here, used by every model AND by the Streamlit app, so a
  typed-in address is cleaned exactly the same way as the city's records.

    norm_text(s)          upper-case, punctuation -> space, single spaces
    norm_street(s)        norm_text + canonical suffix ("Street" -> "ST")
    street_number(s)      leading house number: "10-12A" -> "10"
    zip5(s)               "2115" / "02115-1234" -> "02115"
    norm_owner(s)         owner name with LLC/TRUST/etc. removed
    is_entity(s)          true if owner looks like a company/trust, not a person
    is_public_owner(s)    true if the owner's NAME may be shown (decision #11)
    display_owner(s)      the name if public, else 'Individual owner'
    categorize(s)         complaint text -> category (see vars.categories)
    title_case(s)         "HEMENWAY ST" -> "Hemenway St"

  Note: DuckDB uses the RE2 regex engine (no lookaheads/backreferences).
#}
{% macro create_udfs() %}
  {%- set suffixes = var('street_suffixes') -%}
  {%- set noise = var('owner_name_noise') -%}
  {%- set markers = var('entity_markers') -%}
  {%- set public = var('public_owner_markers') -%}
  {%- set personal = var('personal_trust_markers') -%}

  create or replace macro norm_text(s) as
    nullif(trim(regexp_replace(regexp_replace(upper(coalesce(s, '')), '[^A-Z0-9 ]', ' ', 'g'), '\s+', ' ', 'g')), '');

  create or replace macro norm_street(s) as
    case regexp_extract(norm_text(s), ' ([A-Z]+)$', 1)
      {%- for variant, canonical in suffixes.items() %}
      when '{{ variant }}' then regexp_replace(norm_text(s), ' [A-Z]+$', ' {{ canonical }}')
      {%- endfor %}
      else norm_text(s) end;

  create or replace macro title_case(s) as
    nullif(array_to_string(list_transform(string_split(lower(trim(coalesce(s, ''))), ' '),
                                          lambda w: upper(w[1]) || w[2:]), ' '), '');

  create or replace macro street_number(s) as
    nullif(regexp_extract(trim(coalesce(s, '')), '^(\d+)', 1), '');

  create or replace macro zip5(s) as
    case when regexp_extract(coalesce(s, ''), '(\d{3,5})', 1) = '' then null
         else lpad(regexp_extract(s, '(\d{3,5})', 1), 5, '0') end;

  {# Noise words are removed twice because adjacent words share a space
     (" LLC INC " -> first pass removes LLC, second removes INC). #}
  create or replace macro strip_owner_noise(s) as
    regexp_replace(s, ' ({{ noise | join("|") }}) ', ' ', 'g');

  create or replace macro norm_owner(s) as
    nullif(trim(regexp_replace(
      strip_owner_noise(strip_owner_noise(' ' || coalesce(norm_text(s), '') || ' ')),
      '\s+', ' ', 'g')), '');

  create or replace macro is_entity(s) as
    regexp_matches(' ' || coalesce(norm_text(s), '') || ' ', ' ({{ markers | join("|") }}) ');

  -- Decision #11: show companies, business trusts and institutions by name,
  -- never private individuals (including personal/family trusts).
  create or replace macro is_public_owner(s) as
    regexp_matches(' ' || coalesce(norm_text(s), '') || ' ', ' ({{ public | join("|") }}) ')
    and not regexp_matches(' ' || coalesce(norm_text(s), '') || ' ', ' ({{ personal | join("|") }}) ');

  create or replace macro display_owner(s) as
    case when s is null then null when is_public_owner(s) then s else 'Individual owner' end;

  create or replace macro categorize(s) as
    case
      {%- for c in var('categories') %}
      when regexp_matches(upper(coalesce(s, '')), '{{ c.pattern }}') then '{{ c.category }}'
      {%- endfor %}
      else null end;
{% endmacro %}
