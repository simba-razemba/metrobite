-- Station-name search needs fuzzy matching, not just substring: the
-- MTA's actual station names ("14 St-Union Sq") don't contain what a
-- student naturally types ("Union Square"), so plain ILIKE fails the
-- exact case called out in HANDOFF.md open issue #4. pg_trgm's
-- similarity() ranks names by shared trigrams regardless of
-- abbreviation (Sq/Square, St/Street), so it's used as a fallback when
-- substring matching finds nothing -- see api/app/search/query.py.

create extension if not exists pg_trgm;

create index subway_stations_name_trgm_idx
  on public.subway_stations using gin (name gin_trgm_ops);
