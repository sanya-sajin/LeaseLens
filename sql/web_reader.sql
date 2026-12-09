-- The website's database login: it can READ the published tables and nothing else.
--
-- Why a separate login? The nightly load uses the all-powerful `postgres` user.
-- The website only needs to read, so it gets a login that *can't* write, drop
-- or see anything outside `app` and `meta`: if the site's password ever leaks,
-- the worst case is someone reading data that's already public. This is the
-- "principle of least privilege".
--
-- Run once in Supabase: SQL Editor -> New query -> paste -> replace CHANGE_ME
-- with a long random password (letters and digits only, so it needs no
-- escaping in a connection string) -> Run. Then delete the query from the
-- editor's history, so the password isn't stored there.
--
-- The nightly load rebuilds schema `app` every night; load_serving_db.py
-- re-grants read access to this role each time, so this only runs once.

create role web_reader with login password 'CHANGE_ME'
    nosuperuser nocreatedb nocreaterole noreplication
    connection limit 20;                             -- a runaway site can't exhaust the database's connections

-- settings applied every time web_reader logs in
alter role web_reader set default_transaction_read_only = on;  -- even a bug can't write
alter role web_reader set statement_timeout = '5s';            -- no query can hog the database
alter role web_reader set idle_in_transaction_session_timeout = '30s';
alter role web_reader set search_path = app, public, extensions;  -- so `similarity()` (pg_trgm) is found

grant usage on schema app to web_reader;
grant select on all tables in schema app to web_reader;
grant usage on schema meta to web_reader;
grant select on meta.load_runs to web_reader;

-- Supabase installs extensions such as pg_trgm in their own schema.
do $$ begin
    if exists (select 1 from pg_namespace where nspname = 'extensions') then
        grant usage on schema extensions to web_reader;
    end if;
end $$;
