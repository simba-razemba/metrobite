# Data Model

Schema lives in `supabase/migrations/`. This doc explains the reasoning
behind it and two deliberate refinements of the simplified data model
described in `docs/PROPOSAL.md`.

## Tables

- **profiles** — one row per authenticated student (extends `auth.users`): name, school, weekly budget.
- **subway_stations** — seeded from the MTA subway stations open dataset.
- **food_spots** — seeded from DOHMH restaurant inspections, enriched by the hand-checked list and community edits.
- **spot_station_distances** — precomputed walking distance for each (spot, station) pair within ~1.2km.
- **favorites** — (user, spot) saves.
- **community_reports** — student-flagged issues (closed, wrong price, etc.) on a spot.
- **meal_plans** / **meal_plan_entries** — a student's weekly plan and its per-day entries.

## Two refinements to the proposal's data model

The proposal's simplified data model listed "distance from the station"
as a column on `food_spots`. That isn't quite right once you look at it
closely: distance isn't a property of a spot alone, it's a property of
a **(spot, station) pair** — a diner in Midtown is near several
stations, each at a different distance. We model this as the
`spot_station_distances` join table instead, precomputed once by the
seed pipeline (`api/app/seed/`) rather than computed at query time. This
keeps the ranking function's main input (walking distance) a flat,
indexed lookup, and it's trivially unit-testable — see
`api/tests/seed/test_distances.py`.

We also chose **plain `latitude`/`longitude` columns with Haversine
distance** over enabling PostGIS. The only true spatial query in the app
is "which station is nearest to my current location," and there are
only ~496 stations — a linear scan is effectively instant at that scale.
PostGIS would add a dependency and a learning curve for no measurable
benefit here. If the app later needs real radius search over a much
larger table, this is the seam where PostGIS would go.

## Why price is nullable with a `price_source`

DOHMH's restaurant inspection data carries no price information at all.
Only the ~300 hand-checked spots (and later, community-submitted spots)
have a real `typical_meal_price_cents`. `price_source` (`hand_checked` /
`community` / `unknown`) makes this provenance explicit and queryable,
so "food under $10 near this station" can filter out spots whose price
we simply don't know, rather than silently treating unknown as free or
guessing.

## Row-level security

Reference data (`subway_stations`, `food_spots`, `spot_station_distances`)
is public-read — anyone can search without logging in. Everything tied
to a specific student (`profiles`, `favorites`, `community_reports`,
`meal_plans`, `meal_plan_entries`) is readable and writable only by that
student, via `auth.uid()` checks. The seed pipeline and any future
moderation tooling write through the Postgres service role, which
bypasses RLS entirely.

## Meal-plan assistant: draft vs. save split

Drafting a meal plan (`POST /meal-plan/draft` on the API) needs no auth
and saves nothing — it's a stateless function from (day, station,
budget) inputs to suggested spots, the same shape as `/search/results`.
Saving a plan happens entirely client-side via `supabase-js`, straight
into `meal_plans`/`meal_plan_entries`, relying on RLS to enforce
ownership. This means the API never needs to verify a Supabase JWT or
know who the student is — a student can draft a plan while signed out,
and only needs to sign in to save it.

`day_of_week` follows 0=Monday..6=Sunday throughout (the web app's
`getWeekStartDate()` computes the most recent Monday, or today if it's
already Monday, as the plan's `week_start_date`). Saving a plan for a
week that already has one overwrites it (delete the old entries, keep
the same `meal_plans` row) rather than erroring or duplicating, since a
student re-drafting the same week is the expected case, not an edge one.
