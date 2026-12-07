# MetroBite — Handoff

Read this first in any new session on this project. It's meant to be
self-contained: goal, stack, every key decision and why, exact current
state, how to run everything, and what's left. `AI_LOG.md` has the
prompt-by-prompt narrative (course deliverable — don't skip updating
it); this file is the "pick up where we left off" summary.

## AI workflow harness (added 2026-12-07)

Agents working here: read `CLAUDE.md` (the rules) and `PLAN.md` first.
`.claude/settings.json` runs `.claude/hooks/guard.py` before edits and shell
commands (blocks applied-migration edits, `.env` access, pushes to master)
and `.claude/hooks/after_edit.py` after API edits (reruns the API tests).
`.mcp.json` gives a read-only Supabase MCP for this project. CI
(`.github/workflows/ci.yml`) builds Postgres from every migration plus
`.github/ci/fixture_seed.sql` and runs all 133 API tests, the 46 guard
tests and the web checks on each push. Overview: `README.md`; evidence:
`docs/EVALUATION.md`.

## Status as of 2026-12-01 (read this first)

Much of the detail further down predates this and describes the local-only
setup; where it conflicts, this section wins. Dated specifics for
everything here are in `AI_LOG.md` (2026-11-17 onward).

**Live:** web on Vercel (`https://metrobite-topaz.vercel.app`, root
directory `web`), API on Render (`https://metrobite-api.onrender.com`, free
plan, sleeps when idle), hosted Supabase (API and seed scripts connect via
the **Session pooler** URI; the Direct connection is IPv6-only and fails
from WSL and Render). Render env: `DATABASE_URL`, `ANTHROPIC_API_KEY`,
`ADMIN_TOKEN`, `WEB_ORIGIN` (must be the Vercel URL, or the browser's CORS
check blocks every request). Vercel env: `NEXT_PUBLIC_SUPABASE_URL`,
`NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_BASE_URL`, all as
**Config** (not Sensitive) and ticked for Production and Preview.

**Added since 2026-11-17:** redesign + logo; "Use my location"
(`GET /stations/nearest`); installable phone app (PWA); AI endpoints return
readable errors instead of "Failed to fetch"; Next.js 16.4.6; community
price prompts + live counter (`GET /stats/community`); vegan / vegetarian /
halal / kosher search via cuisine and names (`dietary_tags` is empty in the
seed); estimated price ranges for unpriced spots (view
`cuisine_price_estimates`); sign-up profile trigger + backfill; password
reset; sort by best match / distance / price; opening hours from
OpenStreetMap with "Open now" (`food_spots.hours`, ~3,200 spots); spots
auto-hidden after two students report them closed, and `/moderate`
(admin page, uses `ADMIN_TOKEN`); 50-request search-accuracy eval.

**Migrations added after the initial deploy** (each must be run in the
Supabase SQL editor before merging the code that needs it):
`20261118000000_cuisine_price_estimates.sql`,
`20261119000000_create_profile_on_signup.sql`,
`20261130000000_flag_spot_after_closed_reports.sql`,
`20261201000000_spot_submissions.sql`.

**Scripts run by hand from WSL (`api/` folder,
`UV_PROJECT_ENVIRONMENT=$HOME/.venvs/metrobite-api`):**
- `uv run python -m app.evals.search_accuracy` — the 45-of-50 criterion
  (latest: 49/50 on 2026-12-01).
- `uv run python -m app.seed.osm_hours_import [--apply]` — refresh hours.
- `uv run python -m app.seed.osm_hours_coverage` — hours coverage check.

**Future work, deliberately not merged: AI price research** (branch
`price-research`, script `app.seed.research_prices`). It asks Claude with
web search to find a typical meal price for each unpriced spot and writes
price, confidence and source link to a CSV for a person to review; it never
writes to the database and stops at a `--max-cost` spending cap. It was
written and unit-tested but never run, so its real accuracy and cost per
spot are unknown. We left it out of the submission because (a) unpriced
spots already show an estimated range from `cuisine_price_estimates` and
students can add prices, (b) a paid run of unknown cost wasn't worth it in
the final week, and (c) every price it found would still need a person to
check before going live. Next step if picked up: run
`--limit 100 --max-cost 6`, hand-check 20 of the results against menus,
and only then add an apply step.

**Still to do before submission** (see the proposal's success criteria):
1. ~~Run the search-accuracy eval~~ — done 2026-11-30: 39/50 first run, 50/50 after
   tuning the search prompt (see AI_LOG.md); 49/50 on 2026-12-01 after
   adding open now / open late (the miss is a judgement call, left untuned). Spot-check fresh requests in
   the usability test, since the prompt was tuned on these 50.
2. ~~Re-run the Playwright e2e suite~~ — done 2026-12-01: 13/13 pass. To
   run it: Docker + `npx supabase start`, then `npx supabase migration up`
   (an existing local database doesn't get new migrations by itself), seed
   with DATABASE_URL set to the *local* URL, start the API without
   ANTHROPIC_API_KEY, move `web/.env.production.local` aside (it overrides
   `.env.local` for builds), `pnpm build && pnpm start`, then
   `pnpm exec playwright test`. Details in AI_LOG.md.
3. Usability test with ~10 classmates: **not run before the presentation** (2026-12-08). Speed and reporting time are reported as not measured; the hiding of flagged spots is now covered by `tests/moderation/test_auto_hide.py`. See `docs/EVALUATION.md`, "Success criteria".
4. Not built yet: a profile / campus-settings page; Recharts budget views;
   the meal plan doesn't use class times or routes. (Adding new spots and
   "open now / open late" in AI search were added 2026-12-01.)
5. ~~UptimeRobot and custom SMTP~~ — done 2026-12-01: UptimeRobot pings
   `/health` every 5 minutes so the Render API stays awake; Supabase sends
   sign-up/reset emails through Brevo SMTP (one key, kept only in Supabase).
6. Final report, using `AI_LOG.md` for where AI helped and where it
   needed fixing.

## Project goal

Manhattan subway-station-based food finder for budget-conscious
students — course project for "Effective Coding with AI." Team of
three (see `docs/PROPOSAL.md` for full roster/roles/rubric). Full
proposal has the problem statement, architecture, tech stack and
success criteria; the summary that matters day to day:

**Scope pivot (2026-11-04): Manhattan-only, not all five boroughs.**
The proposal and the seed pipeline originally covered all of NYC; the
team decided to narrow scope to Manhattan only (it's the borough where
the "cheap food near a subway stop" problem is sharpest, and it keeps
the hand-checked price list focused rather than spread thin across five
boroughs). `app/seed/dohmh_food_spots.py` and `app/seed/mta_stations.py`
now filter to Manhattan at the source (DOHMH's `boro` field, MTA's
`borough` code `"M"`); the local DB had its non-Manhattan
`food_spots`/`subway_stations` rows deleted (cascading to their
`spot_station_distances`) in the same session, and 84 of the 322
hand-checked independent businesses in `independent_prices.py` were
removed because they were outside Manhattan. See AI_LOG.md's
2026-11-04 entry for the full before/after numbers.

Four must-have features: (1) find food by station + budget with a map,
(2) plain-English search via an LLM that proposes filters the student
reviews before anything runs, (3) a weekly budget meal-plan assistant
that can only pick real spots from the database, (4) community
recommendations (favorites + flagging closed/wrong spots).

12-week timeline: weeks 1-3 data model/seed, 4-6 search/map/auth, 7-9
the two AI assistants, 10-12 polish/testing/docs/report. **We are in
weeks 10-12.**

Repo: `C:\Users\simba\repos\metrobite`, pushed to
`https://github.com/simba-razemba/metrobite` (private), branch
`master`, no PR workflow in use so far — commits go straight to
`master`.

## Stack & layout

- `/web` — Next.js 16 (TypeScript, Tailwind, MapLibre), pnpm. App
  Router, client components (`"use client"`) throughout since every
  page needs browser-side Supabase auth state. Supabase client via
  `@supabase/ssr` (`web/src/lib/supabase/{client,server,middleware}.ts`,
  `web/src/lib/supabase/database.types.ts` is codegen'd from the
  schema — regenerate with `supabase gen types typescript --local`
  after any migration, and re-patch the missing
  `__InternalSupabase: { PostgrestVersion }` key by hand, see Known
  gaps below).
- `/api` — FastAPI, managed with `uv`. Calls Claude (model string
  `claude-opus-5`, see `api/app/main.py`) for two things only:
  structured-output search-filter parsing and meal-plan drafting. No
  other AI usage. CORS locked to `WEB_ORIGIN` (defaults to
  `http://localhost:3000`).
- `/supabase` — local Supabase stack (Postgres, Auth, REST) via
  `supabase start` (through `npx supabase`, no global install).
  Schema lives in one migration: `supabase/migrations/20261012000000_init.sql`.
  `[analytics]` is disabled in `supabase/config.toml` (the bundled
  Logflare container fails its own health check locally and tears the
  stack down otherwise — unrelated to our schema).
- `/docs/PROPOSAL.md` — the original submitted proposal (team roles,
  rubric, success criteria, risk plan). Treat as the spec to satisfy,
  not as always-accurate-to-the-code.
- `/docs/DATA_MODEL.md` — schema rationale and the two deliberate
  refinements vs. the proposal's simplified model.
- `AI_LOG.md` — one dated entry per work session, prompt-by-prompt:
  what we asked, what came back, what we had to fix. This is itself a
  course deliverable (the "where AI helped / where we had to fix it"
  report draws directly from it) — append to it every session, don't
  just edit this handoff.

## Key decisions (see DATA_MODEL.md and AI_LOG.md for full reasoning)

- Distance is a `spot_station_distances` join table, not a
  `food_spots` column — a spot is near several stations, each at a
  different distance.
- No PostGIS — plain `latitude`/`longitude` + Haversine, fine at ~153
  (Manhattan) stations; documented as the seam where PostGIS would go
  if a much larger table ever needed real radius search.
- Price is nullable with a `price_source` enum (`hand_checked` /
  `community` / `unknown`); a budget filter *excludes* unknown-price
  spots rather than guessing or treating unknown as free.
- AI features are resilient, never hard dependencies:
  `/search/parse` has a manual "search without AI" fallback in the
  UI (triggered automatically on a 503); `/meal-plan/draft` falls
  back to the already-ranked top candidate per day if the key is
  missing or the call fails (`source: "fallback_top_ranked"` on the
  returned entry, surfaced in the UI).
- AI picks (search filters, meal-plan spots) are always validated
  against real DB data before being trusted; a hallucinated or
  cross-day id is silently dropped, never surfaced as if it were real.
- Meal-plan **drafting** is stateless and needs no auth — same input
  shape as `/search/results` (station/budget/day in, suggestions
  out). **Saving** a plan goes straight from the browser to Supabase
  via `supabase-js`, relying on RLS (`auth.uid() = user_id`) instead
  of the API verifying a JWT. Saving a plan for a week that already
  has one overwrites it (delete old entries, keep the `meal_plans`
  row) rather than erroring or duplicating.
- **Favorites follow the exact same split**: no API route at all.
  `FavoriteButton` (`web/src/components/FavoriteButton.tsx`) does
  insert/delete/status-check straight against Supabase, RLS-enforced.
- **Community reports follow the same split too**:
  `ReportButton` (`web/src/components/ReportButton.tsx`) inserts
  straight into `community_reports` via `supabase-js`, RLS-enforced,
  no new API route. Deliberately kept to insert-only from the client —
  see the schema note below and Open issues #3.
- **Price submissions follow the same split, with one twist**: a
  student's submission never writes `food_spots` directly. It inserts
  into `price_submissions` (own-rows-only RLS, like favorites/reports),
  and a `SECURITY DEFINER` trigger (`recompute_spot_price()`,
  `supabase/migrations/20261101000000_price_submissions.sql`)
  recomputes `food_spots.typical_meal_price_cents` as the median of all
  submissions and flips `price_source` to `'community'` — unless the
  spot is `'hand_checked'`, which a submission never overwrites. This
  needed no new client-side RLS `update` policy on `food_spots` and
  sidesteps the moderation question still open for community reports.
- Chain-restaurant prices were backfilled by researching one price
  per chain *name* (Dunkin', Starbucks, McDonald's, ...) rather than
  hand-picking individual addresses — much broader coverage per unit
  of research effort, since a chain's menu price is standardized and
  publicly posted. This is explicitly **not** the same confidence as
  physically checking one address's posted price — documented as a
  caveat directly in the script's docstring so it never gets silently
  treated as equivalent to the proposal's ~300 hand-checked
  independent spots (those still don't exist).

## Current state (all pushed to `master`, all green)

### Schema (`supabase/migrations/`)

Tables: `profiles`, `subway_stations`, `food_spots`,
`spot_station_distances`, `favorites`, `community_reports`,
`meal_plans`, `meal_plan_entries`, `price_submissions`. Full RLS on
every table — reference data (`subway_stations`, `food_spots`,
`spot_station_distances`) is public-read; everything else is
own-row-only via `auth.uid()`. `community_reports` still only has
`select`/`insert` policies for the reporter — **no `update`
policy** — by design; resolving a report goes through the API's
direct `DATABASE_URL` connection (bypasses RLS) instead, gated by
`ADMIN_TOKEN` (see Open issue #3 and the API endpoints list below).
`price_submissions` works around the equivalent problem for prices
via a trigger instead — see Key decisions. `pg_trgm` is enabled
(`20261117000000_station_fuzzy_match.sql`) for fuzzy station-name
matching — see Open issue #4.

### Data (local Supabase, seeded, Manhattan-only)

- **153 subway stations** (MTA open dataset, filtered to
  `borough = "M"`). Before the 2026-11-04 Manhattan-only pivot this was
  496 (all five boroughs); the other 343 rows were deleted from the
  local DB, not just excluded from new seeds.
- **10,556 DOHMH-inspected restaurants** in Manhattan, deduped to most
  recent graded inspection per `camis` (filtered to `boro = 'Manhattan'`
  server-side in the Socrata query). Before the pivot this was 26,844
  across all five boroughs; the non-Manhattan rows were deleted (see
  AI_LOG.md's 2026-11-04 entry for the cleanup method — DOHMH's `boro`
  field was re-fetched per `camis` to decide what to delete, since
  `food_spots` itself has no borough column). A full re-seed
  (`cd api && uv run python -m app.seed.run`) was run again after the
  Manhattan-only source filters landed, confirming 153/496 stations and
  10,556/10,556 restaurants usable straight from the two sources — safe
  to re-run any time (needs `DATABASE_URL`; price fields are
  insert-only, never clobbered by a re-seed, and both source fetchers
  now only ever return Manhattan rows — see `api/app/seed/db.py`,
  `api/app/seed/dohmh_food_spots.py`, `api/app/seed/mta_stations.py`).
- **172,573 spot↔station walking-distance links** (within ~1.2km),
  down from 248,687 pre-pivot — the drop is proportionate to the spot
  count drop, not a bug.
- **2,042 spots have real prices**, `price_source='hand_checked'`
  (per a direct DB count):
  - 831 via `api/app/seed/hand_checked_prices.py` (41 chain names —
    one entry, Papa John's, has no active Manhattan rows to match).
    Re-run with `cd api && uv run python -m app.seed.hand_checked_prices`
    — idempotent and safe after any reseed.
  - 1,035 more across **760 independent (non-chain) Manhattan
    businesses** via `api/app/seed/independent_prices.py` — past the
    proposal's ~300 hand-checked independent spots target. Each price
    was researched individually (current menu/delivery listing or
    recent press), not estimated; a few names are generic dollar-
    slice-shop names NYC's budget pizza counters commonly share (e.g.
    "$1.50 Fresh Pizza"), documented in the script's docstring. 727 of
    the 760 are true single-location independents (the
    `count(*) = 1` query pattern documented in next-step #4); the rest
    are mini-chains (8-28 Manhattan locations each) — plus nine cases
    (Roberta's, Dinosaur Bar-B-Que, Musaafer, NADC Burger, Nana's
    Green Tea, NeueHouse, Nikko, Niku X, No Fork) that are
    multi-location chains in the real world but happen to have only
    one DOHMH-registered Manhattan row in this seed data, noted in
    their docstring comments.
    Re-run with `cd api && uv run python -m app.seed.independent_prices`
    — also idempotent and safe after any reseed. **Caution for future
    batches (discovered batch 66):** the `count(*) = 1`-by-exact-name
    test can be fooled when the same real-world chain registers one
    Manhattan location under a *differently spelled* DOHMH name than
    its other locations — e.g. "7 STREET BURGER" (1 row) vs. "7TH
    STREET BURGER" (16 rows, same brand). Always spot-check a
    candidate's address and search for near-identical alternate
    spellings before trusting a lone `count=1` result.
  - **84 formerly-hand-checked independent businesses were removed
    from `independent_prices.py` on 2026-11-04** because they were
    outside Manhattan (Di Fara Pizzeria, Peter Luger, Lucali, Lilia,
    Juliana's Pizza, Hometown Bar-B-Que, and 78 others — Brooklyn,
    Queens, the Bronx and Staten Island spots researched across
    batches 1-59 before the Manhattan-only decision). Full before/after
    list in AI_LOG.md's 2026-11-04 entry. The batch-by-batch research
    narrative for how the remaining 238 were found (batches 1-59,
    2026-10-3x through 2026-11-0x) lives entirely in AI_LOG.md now —
    not duplicated here — to keep this file from growing unbounded as
    research continues.
- Every other spot is still `price_source='unknown'` until a student
  submits a price for it (see `price_submissions` above) or it gets
  hand-checked. Exact counts drift slightly between reseeds since NYC
  Open Data itself changes.

### API endpoints (`api/app/main.py`)

- `GET /health`
- `POST /search/parse` — free text → `SearchFilters` via Claude
  structured output. 503 if `ANTHROPIC_API_KEY` unset; 502 on a
  Claude API error.
- `GET /search/results` — `station_query` (+ optional
  `max_price_cents`, `cuisine`, `dietary_tags[]`) → resolved station +
  ranked spots (distance/price/grade/popularity). 404 if the station
  query doesn't resolve.
- `POST /meal-plan/draft` — `days[]` (day_of_week/meal_label/station_query)
  + optional `weekly_budget_cents`/`dietary_tags` → `entries[]` +
  `unresolved[]`. Never requires auth, never saves.
- `GET /moderation/reports` (optional `status`, default `open`) and
  `POST /moderation/reports/{id}/resolve` (`resolution`: resolved/rejected,
  optional `spot_status`: active/closed/flagged) — community-report
  moderation, see `api/app/moderation/reports.py`. Requires an
  `X-Admin-Token` header matching `ADMIN_TOKEN` in `api/.env`; 403 if
  wrong, 500 if `ADMIN_TOKEN` isn't configured.

### Web pages (`web/src/app/*`)

- `/` — real MetroBite landing page (hero + CTA to `/search`/`/signup`,
  a 3-step "how it works," a 3-feature summary), replacing the old
  stock Next.js starter page.
- `/login`, `/signup` — Supabase email/password auth, profile row
  created on signup.
- `/search` — plain-English box → AI-parsed filters (reviewable) or
  manual fallback → ranked results + MapLibre map. Each result has a
  `FavoriteButton`, a `ReportButton`, and a `PriceSubmissionButton`
  when signed in.
- `/plan` — 7-day station-per-day form + weekly budget + dietary tags
  → draft → remove unwanted days → save (upsert-by-week, RLS-enforced).
- `/favorites` — "my spots" list for the signed-in user (embedded
  Supabase select `favorites -> food_spots(...)`, no N+1 queries),
  each with an unsave button via the same `FavoriteButton`, plus a
  `ReportButton` and `PriceSubmissionButton`.

### Tests

62 pytest (`api/tests/`, incl. `seed/`, `search/`, `mealplan/`,
`moderation/` (`api/app/moderation/reports.py`, DB-integration tests),
`test_moderation_auth.py` (the `ADMIN_TOKEN` gate, DB stubbed via
`dependency_overrides`), and a top-level `test_price_submissions.py`
testing the `price_submissions` trigger directly at the SQL level —
there's no Python module wrapping it, students submit straight from
the browser). Tests needing a live DB are skipped automatically if
`DATABASE_URL` isn't set. 13 Playwright (`web/e2e/`), all passing against the real
local stack (not mocks) — `auth`, `homepage`, `plan`, `search`,
`favorites`, `reports`, `price-submissions`, `supabase` (RLS-boundary
check with the anon client).

```
cd api && uv run pytest
cd web && pnpm exec playwright test   # needs both dev servers + local Supabase running
```

Playwright's `webServer` config reuses an already-running dev server
on :3000 (`reuseExistingServer: !process.env.CI`) rather than
starting its own — so start `pnpm dev` yourself first if you want to
watch it run, or just let Playwright launch one.

Test accounts: no persistent seeded user. Every signed-in test (and
every manual QA pass so far) signs up a fresh unique account
(`` `test-${Date.now()}@example.com` ``-style email, password
`testpassword123`). There is no "the test account" to reuse.

## Environment setup

### Local Supabase

```
npx supabase start     # first run pulls containers, can take a while
npx supabase status    # prints DB_URL, API_URL, ANON_KEY, SERVICE_ROLE_KEY, etc.
```

Standard local values (also in both `.env.example` files):
`DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres`,
API at `http://127.0.0.1:54321`, Studio at `http://127.0.0.1:54323`.

### `api/.env` (gitignored — not committed, create from `api/.env.example`)

```
ANTHROPIC_API_KEY=...
SUPABASE_URL=http://127.0.0.1:54321
SUPABASE_SERVICE_ROLE_KEY=...   # from `supabase status`
DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres
ADMIN_TOKEN=...   # any string for local dev; gates /moderation/* (see Open issue #3)
```

**Dev/test convention, re-confirmed this session:** the whole test
suite (pytest + Playwright) assumes `ANTHROPIC_API_KEY` is *absent*
from the running API process, so `/search/parse` returns 503 and
every signed-in Playwright test exercises the manual-fallback path.
Sourcing the real key into the API process (e.g. to live-test the AI
paths per open issue #2) breaks every one of those tests with a
different error — restart the API with only `DATABASE_URL` set (not
the key) before running the suite again.

**`ANTHROPIC_API_KEY` gotcha, hit a prior session:** a key copied from
the Anthropic Console can be an **org-level key not scoped to a
workspace** (format `sk-ant-usr-...`) — the API then rejects every
request asking for an `anthropic-workspace-id` header, which the app
doesn't send. Fix: in the Console, select a **specific workspace**
(not "All workspaces") before creating the key — that key format and
behavior should look standard. Separately, a correctly-scoped key can
still fail with "credit balance too low" if that workspace has no
billing set up — check Plans & Billing. A real key *is* saved in
`api/.env` right now but **its workspace has no credits**, so the
two AI code paths are still only verified via their fallback logic,
never against a real completion. Billing needs to be added before
that can change.

### `web/.env.local` (gitignored, create from `web/.env.example`)

Standard local Supabase URL/anon key, same as above.

### Running everything locally

```
# terminal 1
npx supabase start

# terminal 2
cd api && uv sync && uv run uvicorn app.main:app --reload   # :8000

# terminal 3
cd web && pnpm install && pnpm dev                          # :3000
```

**Windows gotcha, hit repeatedly across sessions:** background dev
servers (and occasionally Docker) survive across sessions and squat
on ports 3000/8000 even after the terminal that started them is gone.
If a server won't start, or `/health` / the web app acts stale or
unresponsive, check before assuming a code bug:

```
Get-NetTCPConnection -LocalPort 3000,8000 -State Listen
Get-Process -Id <OwningProcess>   # confirm it's actually stale before killing
Stop-Process -Id <pid> -Force
```

## Open issues / known gaps

1. **Most independent (non-chain) spots still have no price data.**
   Chain spots are backfilled (831/10,556 Manhattan spots, see above),
   794 more are covered by `independent_prices.py` (519
   individually-researched independent Manhattan businesses — this
   passed the proposal's ~300-spot target before the 2026-11-04
   Manhattan-only pivot removed 84 non-Manhattan ones; now back past
   target after batches 60-81 added 281 more), and students can now
   submit real prices via `PriceSubmissionButton` (updates the median
   live). Coverage still skews toward mini-chains with several
   Manhattan locations each (more rows per unit of research), and
   single-location coverage up through batch 46 skewed toward
   mid/high-end spots; batch 47 onward shifted to a budget-first
   strategy, batch 57 onward additionally focused specifically on
   Manhattan, and batches 60-73 (post-pivot, with Manhattan now the
   only scope) continued budget-first, batches 61-64 running into a
   persistent shared web-search-budget constraint that capped
   per-batch yield regardless of candidate count until batch 65 ran in
   a fresh session and confirmed the budget resets per-session — but
   batch 73 then re-exhausted that same long-running session's budget
   again, confirming this is a recurring cost of staying in one
   session across many batches rather than a one-time fluke (see
   next-step #4 note); batch 66 also found the candidate-selection
   method needs a manual DB cross-check for chains hiding behind a
   differently-spelled single DOHMH row (see next-step #4 caution),
   confirmed again in batch 67 (Balade, Beyond Sushi), batch 69
   (Donut Pub, Dear Irving — both missed by the research fork's own
   flagging and caught only on DB verification), and batch 73
   (Massawa Foods/Masawa); batch 70 fixed the flagging gap by
   requiring an explicit multi-location check on every candidate,
   which worked and held in batch 71 (3 flagged concerns, all
   correctly resolved as closed-sibling cases) and batch 72 (5
   deliberately-included known-chain candidates, all correctly
   skipped outright by the fork). 328 of the 361 businesses are true
   single-location independents, via the `count(*) = 1` query pattern
   documented in next-step #4. That slow pass is ongoing, not
   exhaustive — plenty of true independents remain unpriced.
2. ~~`ANTHROPIC_API_KEY` is set but unusable~~ — **resolved 2026-11-17**,
   see AI_LOG.md. Created a proper workspace-scoped `sk-ant-svc-...` key
   with billing on that workspace (the old `sk-ant-usr-...` key was
   org-level, not workspace-scoped). Live-tested both AI endpoints for
   real: `/search/parse` worked correctly first try; `/meal-plan/draft`
   surfaced and fixed a real prompt bug (see below). **New gotcha found:**
   `api/main.py` never actually loads `.env` itself (no `python-dotenv`
   call despite it being a dependency) — `ANTHROPIC_API_KEY` and the other
   vars must be exported into the shell before `uvicorn` starts
   (`set -a && source .env && set +a`) or the app silently behaves as if
   unconfigured, same symptom as a bad key. Worth fixing properly (load
   `.env` in `main.py`) so the documented `uv run uvicorn app.main:app
   --reload` command works on its own.
   **Real bug found and fixed via this live test:** `_format_candidates_prompt`
   in `api/app/mealplan/draft.py` labeled days as bare `"Day {day_of_week}"`;
   for a single-day request with `day_of_week=1` (Tuesday), the model
   reliably misread "Day 1" as "the first/only day in the list" and echoed
   back `day_of_week=0` — confirmed wrong 4/4 times, every other day value
   and every multi-day case was correct. The existing cross-day validation
   caught the mismatch and fell back to the top-ranked candidate exactly as
   designed (no wrong day was ever surfaced to a student), but the
   underlying prompt ambiguity was real. Fixed by naming the weekday
   explicitly (`day_of_week=1 (Tuesday, Lunch)`) and telling the model
   explicitly to echo the literal integer, not infer it from list position
   — re-verified 4/4 correct after the fix, confirmed end-to-end through
   the real HTTP endpoint (`source: "ai"`, not `"fallback_top_ranked"`).
   One existing unit test asserting the old `"Day 0"` string format was
   updated to match. 46 pytest still green.
3. ~~Community-reports UI is built (flag from `/search` and
   `/favorites`), but moderation is not.~~ — **resolved 2026-11-17**,
   see AI_LOG.md. `community_reports` still has no client-side `update`
   RLS policy by design (a report is filed but never resolved through
   the client); moderation goes through two new API endpoints instead,
   using the API's existing `DATABASE_URL` connection (already bypasses
   RLS, same as seeding) and gated by a shared `ADMIN_TOKEN` header —
   deliberately not a DB mod role or reporter self-resolve, since this
   is a one-instructor course project. A report never flips
   `food_spots.status` automatically; a moderator must pass
   `spot_status` explicitly when resolving. See `api/app/moderation/reports.py`
   and the API endpoints list below. No admin UI yet — moderation is
   done via direct API calls.
4. ~~Station-name matching is literal substring (`ILIKE`), not
   fuzzy~~ — **resolved 2026-11-17**, see AI_LOG.md. Correction to this
   issue's own prior wording: the AI search parser extracts
   `station_query` verbatim from what the student typed (e.g. "Union
   Square") — it does *not* resolve real MTA names itself, so
   `/search/results` had exactly the same gap as `/plan`'s manual
   inputs, not just the latter. `find_station` (`api/app/search/query.py`)
   now falls back to `pg_trgm` trigram similarity (migration
   `20261117000000_station_fuzzy_match.sql`) when substring matching
   finds nothing, with a threshold (0.3) picked by checking real
   queries against real station names and against nonsense queries.
   Live-verified through both `/search/results` and `/meal-plan/draft`
   against the real DB, not just unit tests.
5. **`web/src/lib/supabase/database.types.ts` needs manual patching
   after codegen.** `supabase gen types typescript --local` omits
   `__InternalSupabase: { PostgrestVersion }` from the generated
   `Database` type (confirmed still true on CLI v2.121.0), which
   `@supabase/supabase-js` needs to resolve the default schema —
   without it every `.from("table")` call silently accepts a plain
   `string`, losing all type safety, with unreadable generic errors
   as the only symptom. Also redirect stderr away from the output
   file when regenerating (`supabase gen types typescript --local 2>/dev/null > file.ts`)
   or CLI log lines get mixed into the TypeScript.
6. ~~The `/` homepage is still the stock Next.js starter page.~~ —
   **resolved**, see AI_LOG.md. A static server component, no new
   client state or API calls; `tsc`/`eslint` clean, verified live in
   a browser (hero, how-it-works, features, header nav links all
   render; CTA buttons route to `/search`/`/signup`).
7. ~~**Everything is local-only.**~~ — resolved 2026-11-17: deployed
   to Vercel (web), Render (API) and a hosted Supabase project; see
   "Status as of 2026-11-30" at the top.
8. **Windows dev-server port-squatting** — see Environment setup
   above, it's bitten multiple sessions now.
9. **Applying a new migration locally currently means `supabase db
   reset`, which wipes all data** (`supabase/seed.sql` is intentionally
   empty — real data comes from `api/app/seed/run.py`, not it). After
   any schema change, re-run `uv run python -m app.seed.run`, then
   `uv run python -m app.seed.hand_checked_prices`, then
   `uv run python -m app.seed.independent_prices`, in that order, or
   the DB will look empty/unpriced. `supabase migration up` would
   apply pending migrations without a full reset — worth switching to
   once there's more than one or two migrations to replay.
10. ~~Six pre-existing duplicate keys in `independent_prices.py`'s
    `PRICES` dict~~ — **resolved** (session after batch 143, see
    AI_LOG.md). The Little Owl, The Odeon, The Polo Bar, The Russian
    Tea Room, Sushi Nakazawa, and Sylvia's each had a leftover older
    entry (pre-dating the project's "cheapest confirmed item,
    address-verified" convention) removed, keeping only the
    already-active later entry per name (2,208 keys, zero collisions,
    AST-verified). **Not yet re-verified against a live DB** — this
    session had no local Supabase/`uv` available; since the kept
    entries were already the active prices (last-occurrence-wins), no
    DB drift is expected, but the next batch that runs
    `app.seed.independent_prices` for real should confirm the spot/
    business counts are still exactly 2,483/2,208.
11. **Vague searches rank cafés first** (found 2026-12-07 on the live
    site). "cheap dinner under $12 near Union Square, open late" put a
    macaron shop and three coffee shops at the top; "lunch under $10"
    did the same. Ranking uses distance, price and grade, not whether a
    spot serves a meal, and these cafés are 1–2 minutes from the
    station with in-budget estimates. Specific searches are fine
    ("pizza under $10 near Union Square, open late": 14 pizza spots,
    all with real prices). A fix would lower the score of
    Coffee/Tea and Bakery/Desserts cuisines when the request names a
    meal; not attempted.
12. **"cheap" alone sets no price limit.** "cheap halal near Union
    Square" leaves Max price empty, so a ~$13 spot came first. Only an
    explicit amount ("under $10") becomes a filter.

## Next steps (weeks 10-12: polish, testing, docs, report)

Roughly in priority order:

1. ~~Add billing to the workspace behind the `ANTHROPIC_API_KEY` in
   `api/.env`, then live-test `/search/parse` and `/meal-plan/draft`
   for real.~~ — done 2026-11-17, see AI_LOG.md and Open issue #2. A
   real prompt bug in `/meal-plan/draft` was found and fixed as a
   direct result (single-day `day_of_week=1` requests). **New
   lower-priority item from this session:** `api/.env` isn't
   auto-loaded by the app (`main.py` has no `python-dotenv` call) —
   fix that so the documented run command works without manually
   exporting env vars first.
2. ~~Build community reports~~ — done (`ReportButton`, see Current
   state and Open issue #3). ~~Moderation side~~ — done 2026-11-17,
   see AI_LOG.md and Open issue #3 (`GET /moderation/reports`,
   `POST /moderation/reports/{id}/resolve`, `ADMIN_TOKEN`-gated).
3. ~~Build a "submit a price" feature — professor-requested
   (2026-10-27 progress-update feedback)~~ — done (2026-11-01):
   `price_submissions` table + `PriceSubmissionButton`, see Key
   decisions and Current state above. Verified end-to-end live in a
   browser (not just unit tests): submitted a real price for a
   previously-unpriced seeded spot, confirmed the trigger updated
   `food_spots` immediately, and confirmed a fresh search reflected it.
4. ~~Hand-check a batch of real independent (non-chain) spot
   prices~~ — the ~300-spot numeric target is done: 760 independent
   Manhattan businesses, 1,035 spots, via `independent_prices.py`
   (research ran 2026-10-3x through 2026-11-10, ninety
   batches). **Still worth doing, lower priority:** only 727 of the
   760 are confirmed true single-location independents (the
   `count(*) = 1` query pattern against `food_spots`); the rest are
   mini-chains (plus nine edge cases — Roberta's, Dinosaur Bar-B-Que,
   Musaafer, NADC Burger, Nana's Green Tea, NeueHouse, Nikko, Niku X,
   No Fork — that are multi-location/multi-city chains in the real
   world but have only one DOHMH-registered Manhattan row in this seed
   data; noted in their docstring comments, not hidden). **Constraint
   from batches
   61-64, confirmed resolved in batch 65:** the research agent's
   web-search
   budget (`CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION`, 200) is a shared
   allowance tied to the whole Claude Code *session*, not a per-fork
   one — it stayed exhausted across batches 61-64 regardless of
   starting a new fork each time, and batch 64 got an explicit tool
   error confirming the gate is hard, not soft. Batch 65 ran in a
   genuinely new session and confirmed the fix: `WebSearch` worked
   normally throughout with no budget errors, and 10 of that batch's 22
   carryover candidates were priced (the other 12 skipped for real
   data-quality reasons — conflicting prices, multi-location, or
   insufficient corroboration — not budget). **Lesson for future
   batches:** if a batch runs into search-budget exhaustion, don't just
   retry with a new fork — start a genuinely new Claude Code session.
   **Caution from batch 66:** the `count(*) = 1`-by-exact-name
   single-location test can be fooled when a chain registers one
   Manhattan location under a differently-spelled DOHMH name than its
   other locations — caught "7 STREET BURGER" (1 row) vs. the same
   brand's "7TH STREET BURGER" (16 rows) only by manually checking
   addresses after the fact; always spot-check for near-identical
   alternate spellings before trusting a lone `count=1` result. Also
   from batch 66: when delegating research to a forked agent, give it
   an explicit "research and report only, no edits/commits" directive
   and verify compliance — a batch-65 fork disregarded that same
   instruction (it has full tool access as a fork) and committed/
   pushed on its own; the result turned out correct on review, but the
   review step was bypassed. Batch 66's fork complied when told
   plainly and reminded of the batch-65 precedent.
   **Confirmed again in batch 67:** two more candidates (Balade, Beyond
   Sushi) each turned out to resolve to two Manhattan DOHMH rows under
   slightly different exact names, the same hidden-chain pattern —
   skipped both for consistency with the 7th Street Burger call rather
   than drawing an arbitrary "how many hidden locations is too many"
   line. Also in batch 67, caught a self-introduced error before
   committing: briefly added a fabricated price for "Blue Ribbon Fried
   Chicken" that the research fork had never actually confirmed (it
   skipped pricing it, flagging multi-location risk only) — DB
   verification resolved the location-count concern but there was
   still no real price to use, so the entry was removed rather than
   kept with an invented number. Lesson: resolving a fork's flagged
   concern doesn't by itself justify adding an entry — there still has
   to be an actual researched price behind it.
   **Batch 68** hit no hidden-multi-location cases, but did flag
   another judgment call worth recording: Campagnola's cheapest
   confirmed item (Caesar Salad, $15.95) is pricier than most
   budget-first exceptions used so far — kept it anyway, consistent
   with this project's long-standing convention of pricing upscale
   restaurants by their genuinely-cheapest item regardless of how
   "cheap" that item is in absolute terms (same convention already
   used for Cafe Boulud $75, Hangawi $26, Estela $32, Marea $41).
   **Batch 69** caught two hidden-chain cases the research fork's own
   flagging *missed* (unlike batches 66-67, where the fork either
   caused or at least flagged the issue itself): "DONUT PUB" (203 West
   14th St) vs. "THE DONUT PUB" (740 Broadway), and "DEAR IRVING" (55
   Irving Place) vs. "DEAR IRVING ON BROADWAY" (1717 Broadway) vs.
   "FARM TO BURGER / DEAR IRVING ON HUDSON" (310 West 40th St) — three
   Manhattan rows of one brand in that last case. Both were priced by
   the fork without any multi-location flag; caught only by my own
   per-candidate DB cross-check before committing. Reinforces that the
   fork's flagging is a helpful signal, not a substitute for verifying
   every candidate myself. Also in batch 69, nearly repeated the
   batch-67 fabricated-price mistake a second time: started writing a
   docstring for "Edith's Sandwich Counter" after confirming its
   Brooklyn sibling didn't disqualify it (same precedent as Roberta's),
   then caught that the fork had never priced it at all (it was a
   flagged SKIP, not a priced entry) — removed before committing.
   **Batch 70 closed the flagging gap:** the prompt now requires an
   explicit multi-location check on *every* candidate (reported as a
   `multi-location check: <finding>` field on every line, not just
   ones the fork happens to notice). It worked — the fork flagged 5 of
   its 17 priced items for a DB cross-check (Four & Twenty Blackbirds,
   Fish Cheeks, Flex Mussels, Folklore Artisanal Tacos, Goat
   Bakeshop); all 5 turned out genuinely safe (each flagged sibling is
   outside Manhattan, or in Flex Mussels' case doesn't show up as a
   second DB row at all). Going forward, keep this explicit-check
   phrasing in every batch's prompt rather than reverting to "flag if
   you notice."
   **Batch 71 confirmed the fix holds:** same explicit-check prompt,
   3 of 15 priced items flagged (Hampton Chutney Company, Harry's
   Italian, Harbs) — each time the fork had correctly identified that
   a real second Manhattan location existed historically but has
   since closed per press coverage, so all 3 were safe to add once
   verified against the DB. No new hidden-duplicate cases found this
   batch.
   **Batch 72 stress-tested the check on purpose:** deliberately
   included 5 candidates known in advance to likely be real chains
   (Lady M, Laduree, La Maison du Chocolat, La Sandwicherie, K.
   Minamoto) to see whether the explicit-check prompt reliably catches
   them. It did — all 5 were correctly skipped outright by the fork
   with specific supporting evidence (exact counts of Manhattan
   addresses per brand), rather than being priced and left for my DB
   check to catch after the fact. This is good confirmation the
   process fix from batch 70 generalizes beyond the cases it was
   originally built to catch.
   **Batch 73 re-hit the web-search-budget wall from batches 61-64** —
   this is the same long-running Claude Code session that's been
   running batches since 60, and by batch 73 it had used its full 200
   WebSearch allowance again. Confirmed with a one-query test fork
   before proceeding (hard error, not soft). A fork sharing this
   session's budget does not get a fresh one — only starting a
   genuinely new session does, as batch 65 established; that option
   wasn't exercised here since the task was "keep going" mid-session,
   not "start fresh." Instead tried the batch-64-style fallback
   (WebFetch-only on guessed official domains, no WebSearch): yield
   was low as expected (4 of 22 "priced" vs. the typical 10-17 with
   WebSearch) and needed *more* scrutiny than usual since there's no
   secondhand corroboration to catch a bad single source. Two of the
   fork's 4 were rejected on my own review: "MacDougal Street
   Alehouse" only had a confirmable beer price (no food item found),
   breaking the project's "typical meal" convention; "Massawa Foods"
   (3153 Broadway) turned out to share a near-identical name with
   "MASAWA" (1239 Amsterdam Avenue) — a differently-spelled Manhattan
   DOHMH row for what's almost certainly the same brand, the same
   hidden-chain pattern as batches 66/67/69, caught only by manually
   broadening the DB search past the address the fork had reported.
   **Lesson:** a WebFetch-only fallback is usable in a pinch but is a
   last resort, not a normal operating mode — if a batch hits this
   wall again, prefer telling the user a fresh session is needed over
   grinding through a low-yield, higher-risk fallback batch after
   batch.
   **Batch 74 found the budget had recovered within the same session**
   (reached via `/compact`, not a brand-new session) — a test
   WebSearch succeeded on the first try, contradicting the prior
   assumption that only a genuinely new session resets the allowance.
   Worth re-testing before assuming exhaustion is permanent for a
   session's remaining lifetime. Also in batch 74: caught a new
   variant of the fabrication-mistake pattern — this time at the
   *candidate-selection* stage rather than the price-entry stage. 4 of
   the 35 names handed to the research fork (Magnolia Bakery, Maman,
   Malatesta Trattoria, Mandoo Bar) were supplied from memory rather
   than the DB-derived candidate list: two were genuine multi-location
   chains (harmless since skipped anyway), one ("Malatesta Trattoria")
   was already priced in the dict from an earlier batch and the fork
   returned a different, conflicting price for it (would have silently
   overwritten a correct existing entry had it gone unnoticed), and one
   ("Mandoo Bar") doesn't exist as an active DB row under that name at
   all. Caught by cross-referencing which names actually appeared in
   the generated candidate file before writing anything. **Lesson:**
   the "only touch what a fork actually priced" discipline isn't
   sufficient by itself — the candidate list fed to the fork also has
   to be mechanically derived from the DB query every time, never
   supplemented from memory, even for well-known business names.
   **Batch 75 kept, rather than skipped, a well-known national chain**
   (Mastro's Steakhouse) after confirming via the standing
   Manhattan-only-scope convention (already used for Nobu, May Kaidee,
   Nami Nori, Ngon, Mari Vanna) that real-world franchise status
   doesn't disqualify a candidate on its own — only *multiple* active
   Manhattan locations do. The fork flagged it per an explicit
   instruction but didn't price it (correctly, since pricing wasn't
   its call to make); priced it afterward based on a quick follow-up
   WebSearch rather than leaving a verified-safe candidate unpriced.
   The other flagged chain, Max Brenner, turned out moot — both its
   Manhattan locations are closed (a 2026 Chapter 11 filing). Also in
   batch 75: Mee Noodle Shop was excluded after the fork found two
   more active Manhattan addresses under the same exact name that
   don't appear as separate DOHMH rows in this dataset — the same
   "real multi-location chain invisible to the DB" pattern as Macaron
   Cafe in batch 74, caught via the fork's own web research rather
   than a DB cross-check (which would have shown nothing wrong here).
   And Maracuja was skipped despite looking priceable: the fork's
   "kitchen closed" sourcing turned out to describe an unrelated,
   different same-named restaurant in Williamsburg, Brooklyn — the
   Manhattan DB row's coordinates confirm ours is a real, distinct
   Lower East Side address, but the sourcing was tangled enough that
   there was no reliable price left to use once the mixup was spotted.
   **Batch 76 resolved three suspected hidden-chain name clusters that
   a pre-flight DB `ILIKE` sweep had flagged but couldn't adjudicate on
   its own**, by asking the fork to research real ownership rather than
   just counting DB rows: Masseria Caffe / Masseria Dei Vini / Masseria
   East (confirmed same ownership group, La Masseria Group — skipped
   all three); Melt Shop (confirmed multi-location NYC chain — skipped,
   corroborated by a separate "Little Beet / Melt Shop" DB row);
   Mido / Mido Omakase West Village (confirmed same "Mido Japanese
   Group," listed together on the group's own site — skipped both).
   Also excluded Mighty Quinn's Barbeque from the candidate list before
   even dispatching the fork, after a pre-flight DB check alone found 5
   active Manhattan rows under that name. **Lesson:** when a DB sweep
   turns up multiple similar-but-not-identical names, it's a prompt to
   have the fork investigate real ownership, not just a yes/no signal
   — a bare row count can't distinguish "same group, different brand
   name per location" from "coincidentally similar names, unrelated
   owners," and both patterns show up in this dataset. Also in batch
   76: Maxi's Noodle 3 was correctly *kept* despite being explicitly
   "the third location" of a chain, because its other two locations
   are both in Flushing, Queens — Manhattan-only scope means a chain
   with exactly one Manhattan presence is still eligible, same logic
   already applied to Mastro's Steakhouse in batch 75.
   **Batch 77 found an even stranger hidden-multi-location shape:**
   Miss Korea / Miss Korea (3FL) / Miss Korea Barbecue "Sun" turned out
   to be one single restaurant at 10 W 32nd St whose three separately
   DOHMH-registered floors are branded JIN/SUN/MEE — a reminder that
   "multiple DB rows under similar names" doesn't always mean multiple
   locations; sometimes it means one location with multiple health
   permits. Also resolved via ownership research rather than row
   counts: Mille-Feuille Bakery / Mille-Feuille Bakery Cafe (same
   owner, Olivier Dessyn, 2 active Manhattan spots — skipped both) and
   Miss Yola's Tacos / Miss Yolo's Tacos (same brand, Vanderbilt Market
   still active + a now-closed Lexington Market location — skipped
   both, since the brand had multiple active Manhattan spots even
   though one has since closed). Mimi Cheng's Dumplings and Miriam
   West Village were each independently confirmed as 2-Manhattan-
   location chains (East Village+Nolita; UWS+West Village) with no
   second DB row to hint at it — only the fork's own research caught
   them, same pattern as Mee Noodle Shop in batch 75. And I caught one
   sourcing mismatch myself this batch: the fork's Mira price was
   sourced to "206 E 34th St," but our DB row for "MIRA" is at 208 E
   34th St — close enough to be suspicious, especially combined with
   the fork's own flag that an unrelated "Mira Sushi & Izakaya" also
   exists in NYC, so it was excluded rather than risk a wrong-business
   price (same caution as Maracuja in batch 75). Batch 77 also surfaced
   a small pre-existing off-by-one drift between this doc's running
   totals and the database's actual state (fixed by querying the DB
   directly for this batch's final numbers instead of trusting
   incremental arithmetic going forward).
   **Batch 78 caught a hidden-chain cluster the fork itself resolved
   correctly on its own:** "MODERN  BREAD & BAGEL" (double space) and
   "MODERN BREAD & BAGEL" (single space) both turned out to be the
   same real-world brand as the already-confirmed 3-location
   "MODERN BREAD AND BAGEL" mini-chain — DOHMH's ampersand-spelled
   rows plausibly correspond to newer 2024-2026 locations (Penn
   Station, Tribeca) under the company's actual branding, vs. the
   existing rows' "AND" spelling; both were skipped rather than priced
   despite each independently passing the `count(*) = 1` test. Also
   skipped: Mocana Bakery (2 active Manhattan rows under near-identical
   names), Mocha Burger / Nome and Mochidoki (both confirmed 2-location
   Manhattan chains), Moge Tee (3-location chain), and Mixue (4+
   location chain) — all correctly flagged by the fork's own research
   rather than needing a DB cross-check. Two judgment calls on venue
   type: kept MO Lounge (Mandarin Oriental's 35th-floor lounge — a
   genuine walk-in-welcome, no-membership food venue), and skipped
   Mogador/Erewhon at Kith Ivy (a $36k-initiation padel/wellness club —
   not publicly accessible). Mission NYC, MM Kitchen Studio, and
   Modern Teashop were skipped as non-qualifying venues (nightclub with
   no food menu; a private event-rental space; a drinks-only dessert
   shop). "Mixe" and "Mmmenfes Inc" were skipped for lack of a
   confirmable exact-match business/price rather than a multi-location
   concern. This batch's single address discrepancy (Moc Mac: fork
   sourced "79 2nd Ave," our DB row is "77 2nd Ave") was judged close
   enough on the same block to be normal source variance rather than a
   wrong-business risk, unlike the sharper mismatches in Mira (batch
   77) and Massawa/Masawa (batch 73) — kept.
   **Batch 79 confirmed another hidden-chain cluster the fork resolved
   via real ownership research:** Momoya, Momoya Chelsea, and Momoya
   Soho are explicitly reported (Commercial Observer, the group's own
   site) as the same three-location restaurant group under owner
   KwangHo Lee — all three skipped despite each independently passing
   the `count(*) = 1` test, same pattern as the Modern Bread & Bagel
   cluster in batch 78. Also caught by the same general multi-location
   check (not a cluster flagged in advance): "Mole" (West Village) and
   "Mole Cantina Mexicana" (UES) are the same restaurant group (Sato
   Inc dba Mole Cantina Mexicana, confirmed via a community board
   filing) under two different DOHMH names — both skipped. Momentea
   Kitchen and Momokawa were each independently found to have an
   undisclosed second active Manhattan location under the same brand
   (Chelsea+Times Square; Rose Hill+UES) with no second DB row to hint
   at it, the same "real chain invisible to the DB" pattern as Mee
   Noodle Shop (batch 75), Mimi Cheng's/Miriam (batch 77) — both
   skipped. By contrast, the "Molly's" cluster (Molly's, Molly's
   Coffee House, Molly's Cupcakes) was checked for shared ownership on
   request and confirmed genuinely unrelated (a 1895 Irish pub, a 2026-
   opened coffee shop, and a single NYC outpost of a Chicago-founded
   chain) — all three priced normally. Moka Mo, Mokafe, Molly's
   Cupcakes, Mom's Kitchen & Bar, Momosan Ramen & Sake, and Mon Amour
   Coffee & Wine are each real multi-city/multi-borough brands but
   confirmed to have only one active Manhattan location, consistent
   with the Manhattan-only-scope convention (same logic as Maxi's
   Noodle 3 in batch 76, Mastro's Steakhouse in batch 75) — all priced,
   not skipped. Mona's was excluded for lack of a confirmable food
   price (primarily a dive bar; "gourmet pizzas" mentioned in
   descriptions but no sourceable menu/price found).
   **Batch 80 caught a sourcing-address mismatch of its own:** the
   fork priced "Morgan Cafe" as the Morgan Library & Museum's public
   atrium café at 225 Madison Avenue, but our DB row for "MORGAN CAFE"
   is actually at 341 9th Avenue (Hell's Kitchen) — not even the same
   neighborhood, let alone block. Excluded entirely rather than use a
   price for what's almost certainly a different, unrelated business,
   the same caution as Mira (batch 77). Two confirmed real chains
   hiding behind single DOHMH names, both caught by the fork's own
   general per-candidate check (not pre-flagged): Monkey Sushi (4
   Manhattan locations) and Moomoochaa (a second Chinatown location
   alongside Union Square). Moonlight was skipped as confirmed closed,
   and Moonstruck Eatery was skipped on a flagged-but-unresolved
   owner-cluster risk — press coverage describes "Moonstruck Diner"
   (1st Ave), a second "Moonstruck Diner" near Bellevue Hospital, and
   "Moonstruck on 3rd" as sharing the same owners, the same shape as
   the Momoya/Mole clusters but not run to ground this batch; worth a
   dedicated ownership check in a future batch rather than guessing
   either way. The requested "Monsieur"/"Monsieur Bistro" check came
   back clean (an East Village cocktail bar vs. a UES French bistro,
   confirmed unrelated — Monsieur itself was skipped anyway for having
   no priceable food item, a drinks-centric bar). The requested
   "Moonburger" check confirmed it's a real vegan-burger mini-chain
   (Brooklyn + Hudson Valley) with only one Manhattan location — kept,
   per the Manhattan-only-scope convention. Three Morgan-building
   food-service candidates got a public-access judgment call: Morgan
   Cafe would have qualified (genuinely public, no ticket required)
   had its address not mismatched our DB row; Morgan Library turned
   out to be the museum's separate, more formal dining room at the
   same address, reported closed; Morgan Broadway Coffee Bar is a
   genuine public street-level coffee shop (not a corporate cafeteria)
   but its DOHMH record shows only a pre-permit/non-operational
   inspection, too new to confidently price. Monte Cafe & Bakery,
   Monkey Cup, and Monty's NYC were each skipped for lack of a
   confirmable price or business match rather than any chain concern.
   **Batch 81 found a genuine duplicate DOHMH registration confirmed
   by our own data, not just the fork's secondhand sourcing:**
   "MORNINGSIDE CAFE" and "MORNINGSIDE PARK CAFE" share the exact same
   address in our DB (353 West 110th Street) — same park kiosk, same
   operator ("Crabman Mike") — priced the former once, skipped the
   latter as the duplicate. Also skipped Mountain House, a confirmed
   "Szechuan Mountain House" chain location (2+ active Manhattan
   spots), and Moshe's Falafel, which the fork flagged as a real
   multi-format risk (a Midtown cart plus a newer UWS brick-and-mortar
   under the same brand) even though it currently reads `count(*)=1`
   in the DB — skipped on that research finding rather than trusting
   the row count alone, the same caution as Mee Noodle Shop (batch 75)
   and the Momentea/Momokawa pattern (batch 79). The requested "Mori"
   vs. "Mori Coffee" check came back clean (a SoHo sushi-omakase
   counter vs. an unrelated Murray Hill matcha café) — both priced,
   including Mori's $125 omakase as its only menu tier (consistent
   with Mitani New York's $700 tasting menu from batch 78). Mr. Purple
   was left unpriced despite a found price, since the fork's own
   multi-location check for it was incomplete (ran into a search-
   budget limit before fully ruling out a second location) — skipped
   pending a real check in a future batch rather than trusting a
   partial one. Morgan's, Moss Cafe, Mott Eatery, Mr. Broadway
   Restaurant, and Mr. Lee's Bakery were each skipped for lack of a
   confirmable business match or price, not a chain concern.
   **Batch 82 closed out Mr. Purple's carryover check:** a fresh
   search confirmed definitively that there is no second Mr. Purple
   location anywhere — priced it this time ($19.00 burger). Skipped
   three others on real multi-location/identity concerns the DB
   `count(*)=1` alone wouldn't catch: Mr. Wu Dim Sum (a confirmed real
   2-location Manhattan chain, 750 7th Ave and 126 University Pl,
   even though only the 750 7th Ave row is DOHMH-registered — same
   caution as Moshe's Falafel in batch 81), Mrs. Fish (confirmed
   closed per Yelp), and Ms. Kim's (the DOHMH address, 8 West 28th
   St, doesn't match the one every other source gives, 6 West 28th
   St — not confident enough it's the same registered business).
   Also skipped Mt. Shootao Hot Pot despite a found "price": the only
   number available was a hot-pot broth-base starting price, not a
   complete meal (real per-person spend is quoted elsewhere as
   $50-100, too vague to use) — same bar that sank 99 Favor Taste in
   an earlier batch. Priced Musaafer ($23.00 dal) as a new instance
   of the Roberta's/Dinosaur Bar-B-Que edge case: a genuine Houston-
   based chain's Manhattan "second outpost," but only one Manhattan
   DOHMH row exists, so it's priced and documented rather than
   skipped. Mudspot was flagged by the fork as sharing an operator
   with other "Mud"-branded formats (Mudtruck cart, a Mudpark kiosk)
   but a DB search for any `MUD%`-prefixed name found only Mudspot
   and the unrelated Mudville9 — no hidden duplicate registration, so
   it was priced. 19 new independent business names added this
   batch, all confirmed via direct DB query (exact name, address,
   `count(*)=1`, `price_source='unknown'`) before being added: Mr.
   Purple, Mr. Taka Ramen, Mrs. Green Salad & Juice, Ms. Wu Savory
   Crepes, Ms. Yoo, Mudspot, Mudville9, Mui Kitchen & Bar, Muje
   ($150 tasting menu, its only price point), Mulligan's, Mumbai
   Masala, Muna, Munchies Crepes, Murals on 54/Randolph's, Murphy's
   Irish Pub, Murphy's Law, Murray Cafe, Murray Hill Diner, and
   Musaafer.
   **Batch 83 added two more genuine multi-city-but-single-Manhattan-
   row edge cases** to the Roberta's/Dinosaur Bar-B-Que/Musaafer
   pattern: NADC Burger (Austin-based chain, also Chicago/Denver/
   Nashville/Vegas, but none of those are Manhattan) and Nana's Green
   Tea (a ~80-location Japan-based matcha chain plus a Las Vegas
   spot, but no other Manhattan/NYC-area location) — both priced.
   Skipped N25 and N25 Nitro Tea as a genuine hidden-chain pair: two
   different DOHMH names/addresses (27 St Marks Pl and 61 Lexington
   Ave) for the same brand, the same pattern as 7th Street Burger
   (batch 66) and Donut Pub/Dear Irving (batch 69). Also skipped "Nan
   Xiang Express Soup Dumplings" (2783 Broadway) as a fast-growing
   sister chain of the already-excluded "Nan Xiang Xiao Long Bao" (2
   DOHMH rows under that other name) — multi-location uncertainty on
   its own siblings, not a clean single independent. Three venues
   were skipped for having no separately-priced food item at all
   rather than any chain concern: Museum of Ice Cream (food bundled
   into admission, and itself a known international chain), Museum of
   Sex (only a stale 2014 source for its cafe), and Music Box Theatre
   (confirmed no in-house food or drink sold). My Cooking Party and
   Muses 35 Bar & Karaoke were skipped as selling only per-person
   class/room packages, not a retail food purchase. Mylk Co. and
   Mushtari Cafe were skipped for lack of any confirmable food-item
   price (drink prices only). Nangman BBQ had one secondhand "out of
   business" signal against DOHMH's active status and other current
   listings — trusted DOHMH as the status source of truth, the same
   call as the Ippudo NY precedent just below. **Self-caught
   inconsistency:** the research fork skipped "Naisnow Tea & Bakery"
   as a multi-location chain (it's the US flagship of the
   international "Nayuki" brand, with a second location in Long
   Island City, Queens) while in the same batch pricing Nana's Green
   Tea and NADC Burger under the exact same only-one-Manhattan-row
   edge-case logic — a real inconsistency, since Queens is no more
   disqualifying than Las Vegas or Austin under this project's own
   precedent. Left it skipped anyway rather than fabricate a price the
   fork never actually sourced; worth revisiting in a future batch
   with a real price lookup rather than retroactively inventing one
   here.
   **Batch 84 caught two more hidden-chain pairs** the DB row count
   alone wouldn't show: "Naranjito Juice" (1349 Amsterdam Ave) vs.
   "Naranjito Juice Bar" (507 West 125th St) — near-identical menus
   and pricing confirmed the same brand under two DOHMH names — and
   "Nerolab" (340 West 40th St, inside the Delta Hotel Times Square)
   vs. "Nerolab Cafe" (725 5th Ave, inside Trump Tower) — same
   company confirmed via its own site. Both pairs skipped entirely.
   Also skipped Naya Express as a genuine 5+ location Manhattan chain
   (its own site lists all five addresses) — a real in-Manhattan
   chain, not an out-of-town edge case like NADC Burger/Nana's Green
   Tea. Three Broadway/entertainment venues were skipped for the same
   reason as Music Box Theatre in batch 83 (concessions exist but no
   priced food menu found anywhere): Nederlander Theatre, Neil Simon
   Theatre, and Nebula (a nightclub — bottle service only, no food).
   National Arts Club was skipped as members-only dining with no
   public pricing. One flagged item was resolved rather than reflexively
   skipped: Naro's DOHMH address ("10 West 50th Street") didn't match
   the restaurant's commonly-cited "610 5th Avenue" Rockefeller Center
   entrance, but a DB check confirmed other DOHMH rows registered at
   both "West 50th Street" and "5 Avenue" addresses in the same
   immediate block — Rockefeller Center spans the full block with
   multiple street frontages, so this isn't a genuine cross-town
   mismatch like the Ms. Kim's case (batch 82); priced it ($40.00
   prix fixe).
   **Batch 85 covered a long run of generic "New ___" Chinese-
   takeout names** (New China, New Dragon, New Dynasty, New Golden
   Dragon/Empire/Star, etc.) — treated the same way as this file's
   dollar-slice-shop cluster: a common longstanding NYC independent-
   takeout naming convention, not a chain signal by itself, since
   each resolved to its own single address/phone/site with no shared
   ownership evidence. Caught one genuine duplicate DOHMH
   registration the same way as Morningside Cafe/Morningside Park
   Cafe (batch 81): "New King Wok" and "New King Wok Restaurant" are
   the same Harlem business at the identical address *and* phone
   number (2025 7th Ave, recently re-registered as "New King Wok Ying
   Inc.") — priced once, skipped the duplicate. Caught one DOHMH
   address error: "New China Tung" is registered in our Manhattan
   seed data at "140 5th Avenue," but every source (Yelp, UberEats,
   ezCater) places the actual business at 140 5th Avenue in **Park
   Slope, Brooklyn** — a same-named street in a different borough;
   skipped for lack of a verifiable Manhattan match rather than
   trusting the DOHMH row's borough. Added a sixth multi-city-but-
   single-Manhattan-row edge case (same pattern as Roberta's/Dinosaur
   Bar-B-Que/Musaafer/NADC Burger/Nana's Green Tea): NeueHouse, a real
   multi-city members'-club chain (also LA/Hollywood, Venice) whose
   only Manhattan location is this one ("NeueHouse Madison Square").
   Skipped Neuhaus outright (not an edge case) since it's explicitly
   its own "ninth Manhattan location," a real in-Manhattan chain like
   Naya Express (batch 84). Two more no-food-menu-style skips
   continued the established pattern: New Amsterdam Theater
   (concessions only, no priced menu) and New Bagel RX (no
   confirmable item price found anywhere).
   **Batch 86 confirmed a hidden-chain pair via real ownership
   research:** "Nino's 46" and "Nino's Ristorante" share the same
   owner (Nino Selimaj) — both skipped, the same pattern as the
   Momoya/Mole clusters (batches 79-80). Also caught two more real
   chains the DB `count(*)=1` reading alone would have missed: Nish
   Nush and Nishida Sho-Ten (part of the "Ramen Joe" mini-chain
   family) each turned out to have a second active Manhattan
   location. Found one more hidden-chain pair of the Nerolab/Nerolab
   Cafe shape (batch 84): "New York City Bagel & Coffee House" and
   "New York City Bagel Coffee House" have identical menus and
   dollar-for-dollar matching prices at two different DOHMH
   addresses — confirmed the same brand, both skipped. Added two more
   multi-city-but-single-Manhattan-row edge cases to the
   Roberta's/Dinosaur Bar-B-Que/Musaafer/NADC Burger/Nana's Green
   Tea/NeueHouse pattern: Nikko (trades as "Nikko Hibachi Asian
   Fusion," part of a real Queens/Hillcrest/Fairfield-CT chain) and
   Niku X (part of the real LA+NYC "Chubby Group" chain) — both
   priced since neither has a second Manhattan location. Two flagged
   clusters checked and cleared as genuinely unrelated: "New Tang's
   Garden" vs "New Tang's Restaurant" (no shared ownership found), and
   no "Nick's Pizza" mini-chain found anywhere (priced as a single
   location). This batch's own direct DB re-count of true
   single-location businesses surfaced the same kind of small
   pre-existing arithmetic drift documented in batch 77 — the
   DB-verified number (581 of 615) is used going forward rather than
   incremental arithmetic.
   **Batch 87 resolved a genuine DOHMH duplicate registration, same
   pattern as Morningside Cafe/New King Wok:** "NOA" and "NOA, A
   Cafe" share the exact same address (34 East 32nd Street) — priced
   once as "NOA, A Cafe," skipped "NOA" as the duplicate. Also caught
   a hidden 4-concept restaurant group via ownership research: "Noi
   Due Cafe," "Noi Due Carne," "Noidue Gelato," and "Noidue Pizza" are
   all the same "Noi Due Hospitality" group — all four skipped. Three
   more real chains were caught despite a clean `count(*)=1` DB
   reading, the same lesson as Nish Nush/Nishida Sho-Ten (batch 86):
   Noel's Pizza (2 Manhattan locations), Nom Wah (a real second
   Manhattan location, "Nom Wah Nolita"), and Nonna Dora's (2
   Manhattan locations). Norm's Pizza was skipped on the same
   grounds — a 4th Manhattan location opened in 2025. Added a ninth
   multi-city-but-single-Manhattan-row edge case to the
   Musaafer/NADC Burger/Nana's Green Tea/NeueHouse/Nikko/Niku X
   pattern: No Fork (its only other location is in the Bronx, outside
   Manhattan) — priced. The four "Nordstrom ___" venues inside the
   Nordstrom NYC flagship got a mixed resolution: Nordstrom Bistro
   Verde and Nordstrom Wolf confirmed as genuine walk-in public venues
   with sourced prices (Wolf separately checked and confirmed not a
   multi-location "Wolf" chain) — both priced; Nordstrom Icon Lounge
   (bundled admission pass, not a specific item price) and Nordstrom
   Shoe Bar (no specific sourced price despite a real food menu) were
   skipped. "No Chewing Allowed" and "No Chewing Allowed!" turned out
   to be the same real multi-stall holiday-market chocolatier chain,
   not two unrelated namesakes — both skipped.
   **Batch 88 caught five real chains via ownership research, the
   same lesson as every prior batch's hidden-chain finds:** Nusret
   Steakhouse (Salt Bae's global Nusr-Et brand), Ocean Prime (Cameron
   Mitchell Restaurants, 17+ US locations), Oak Berry (Oakberry Açaí
   Bowls, 5+ Manhattan locations alone), Obica Mozzarella Bar (two
   active NYC locations under the identical name, directly disproving
   a clean `count(*)=1` reading), and Oda House (an identically-named
   second location in Brooklyn) — all five skipped. Oasis Jimma Juice
   Bar and Oasis Juice Bar turned out to be the same Harlem-founded
   brand (the latter just a shortened alias used by some aggregators),
   not two separate businesses — both skipped. A hotel-restaurant
   public-access question was resolved both ways: "Nosh! - Courtyard
   by Marriott" is a replicated hotel-brand concept across multiple
   Manhattan Courtyard properties — skipped; "NY Edition Hotel," by
   contrast, houses The Clocktower, a distinct Michelin-starred
   restaurant unique to that address and open to walk-in non-guests —
   priced, per the existing convention of treating single-address
   hotel restaurants as independent even when the hotel brand is a
   chain. Noz 17 and Noz Market share an owner/chef (also behind Sushi
   Noz, not in this batch) but are different restaurants at different
   addresses — both kept, consistent with how the pre-existing
   Nobu-chain entries are each priced individually despite common
   ownership. One address mismatch was flagged and resolved by direct
   DB check rather than assumed: web research suggested "O Ohayo Bread
   House" might only exist in Brooklyn, but the DB's own address for
   that exact name (271 Grand Street) is a genuine Manhattan address —
   confirmed real, just skipped for lack of a findable price, not as a
   phantom listing. Net: 36 new independent businesses added; the
   direct DB-verified single-location count came back as 653 of 686
   (one more than the 652 that batch 87's 616 + 36 would predict —
   the same small, harmless arithmetic drift documented in batch 77,
   resolved the same way: trust the DB count going forward).
   Separately, researching Ippudo NY (321 West 51st Street) surfaced
   back in batch 63 that the restaurant's own site says that location
   closed and won't reopen until Spring 2027 — the `food_spots` row
   there still shows `status='active'` per DOHMH data; left as-is
   (DOHMH is the status source of truth here) but worth a look if this
   comes up again.
   **Batch 89 covered "O'Donoghue's" through "Omakase by Tento"
   alphabetically.** Caught four hidden-chain pairs via ownership
   research, each independently missed by a clean `count(*)=1` DB
   reading: "OL'DAYS" and "OLDAYS" (same Buenos Aires-founded "Ol'Days
   Coffee" chain, 2 active Manhattan locations under differently-cased
   DOHMH names); "OLDE CITY" and the two differently-addressed "Olde
   City Cheesesteaks & Brew" rows (same Evan Stein-owned chain, 4
   active Manhattan locations total); "OLIVER'S CAFE" and "OLIVER'S
   CAFE 58" (same brand per shared catering/delivery listings, 2
   Manhattan locations); and "OLLIE'S CHINESE RESTAURANT"/"OLLIES
   42ND" (same family-owned "Ollie's Restaurant Group," 4 Manhattan
   locations) — all eight names skipped. "OFFICE HOURS" and "OH K-DOG
   & EGG TOAST" were also skipped on real multi-location findings (a
   DMK Restaurants concept with a second Manhattan site; a 28-location
   chain with a second NYC/Manhattan site), and "OKIBORU"/"OKIBORU
   HOUSE OF UDON" were skipped as confirmed sister restaurants under
   one ownership. "OLIVE GARDEN" was excluded outright before research
   (obvious national chain). Five candidates were skipped for lacking
   a confirmable priced food item (O'Hanlon's, Obvio, Ohana Exhibition
   Kitchen — an event space, not a public-menu restaurant — Ohhi Deli
   and Kitchen, Okatte Tanto), and one ("Odre Yeoul") was skipped on
   conflicting open/closed signals rather than trusted either way.
   31 new independent business names were priced and added, all
   confirmed via direct DB query (exact name, address, `count(*)=1`,
   `price_source='unknown'`) before being added, and all 31 passed a
   second manual `ILIKE` sweep for near-identical alternate spellings
   with no hidden duplicates found — a clean batch on that front,
   unlike several recent ones. DB-verified totals after this batch:
   718 independent businesses (993 priced spots), 685 of them true
   single-location independents.
   **Batch 90 covered "Omakase Osukaa" through "Osteria Al Doge"
   alphabetically**, plus "Oren's Daily Roast" (a name the DB sweep
   had initially missed and caught on a second pass). **A real
   correction to a previous batch's entry, not just a new-batch
   skip:** researching this batch's "ORIGINAL RAY'S PIZZA" (811
   Lexington Avenue) turned up clear evidence that "Famous Original
   Ray's Pizza" is a licensed 4-location Manhattan chain (462 Columbus
   Ave, 736 7th Ave, 831 7th Ave, and 811 Lexington Ave) — and that
   736 7th Ave is the exact address already priced in an earlier
   batch as "FAMOUS RAY'S PIZZA," documented then as "one of several
   unrelated businesses using the Ray's name." That was wrong: the
   736 7th Ave row is one of this specific licensed chain's 4
   locations, not an unrelated independent, despite being registered
   under a differently-spelled DOHMH name than the other 3 (the same
   hidden-chain-under-a-different-name pattern as 7th Street Burger,
   Donut Pub, Nerolab, etc.). The old "FAMOUS RAY'S PIZZA" entry was
   removed from `independent_prices.py` and its DB row reverted to
   `price_source='unknown'`; the new "ORIGINAL RAY'S PIZZA" candidate
   was skipped on the same grounds. **Lesson:** a hidden-chain finding
   can retroactively invalidate an older, already-committed entry —
   worth checking whether a newly-confirmed chain's other locations
   include an address this project already priced under a different
   name, not just skipping the new candidate and moving on.
   One omakase-counter "same restaurant, two DOHMH rows" case, the
   same pattern as Miss Korea (batch 77)/Morningside Cafe (batch
   81)/NOA (batch 87)/New King Wok (batch 85): "OSAMIL" and "OSAMIL
   UPSTAIRS" are the same Koreatown gastropub at 5 West 31st Street —
   the latter is just the second-floor cocktail bar, accessed through
   the same entrance, not a separate business. Priced "OSAMIL" (the
   restaurant); skipped "OSAMIL UPSTAIRS" as the duplicate.
   Two more real chains caught via research rather than a bare row
   count: "OOTOYA CHELSEA" (a real 3-Manhattan-location chain — Chelsea,
   Times Square, Union Square) and "ORA'S MARKET" (a real 5-location
   chain spanning 3 Manhattan addresses — Times Square, W 37th St, and
   Wall St — plus Long Island City). "ORWASHERS" was also skipped on
   the same grounds (a real 2-Manhattan-location bakery chain, UES +
   UWS). Two more multi-city-but-single-Manhattan-row edge cases were
   added to the running Musaafer/NADC Burger/Nana's Green
   Tea/NeueHouse/Nikko/Niku X/No Fork pattern: "OMEN AZEN" (a 3-location
   Kyoto, Japan chain with only this one outpost outside Japan) and
   "OREN'S DAILY ROAST" (its only other active location, "AvaBrew by
   Oren's," is in Brooklyn, outside Manhattan).
   Three venues were skipped for lacking a confirmable walk-in food
   item price, not a chain concern: "ONE WORLD OBSERVATORY" (its
   restaurant requires a paid observatory admission ticket to access —
   bundled admission, same call as Nordstrom Icon Lounge), "OPUS" (a
   nightlife lounge at that address with an entry fee and drinks only,
   no food menu found), and "OS NYC" (a gaming lounge/barcade; food
   service was reported as not yet available). "ONE STAR" was also
   skipped — its only menu items found were bar snacks ($1 cheez-its,
   $3 pop-tarts), not a real meal item. "ONE 4 ONE" and "ORA LA CASA DE
   LAS FLORES" were skipped for having a real food menu but no specific
   sourced per-item price (only a package price or vague descriptions).
   "ON THE ROCKS" (a whiskey bar) and "OST CAFE" (unreliable/outdated
   pricing sources) were skipped on similar grounds. "OMONIA CAFE" was
   skipped as a confirmed 3-borough chain (Astoria, Brooklyn, and this
   Manhattan location). Two differently-named, differently-owned
   restaurants that could have been mistaken for a hidden-chain pair on
   name similarity alone were checked and confirmed unrelated: "OSAKA
   FUSION SUSHI & BBQ" (Times Square) and "OSAKA SUSHI NYC" (a kosher
   restaurant, Upper East Side) — priced both separately.
   DB-verified totals after this batch: 760 independent businesses
   (1,035 priced spots), 727 of them true single-location
   independents.
   **Process note: this batch's research fork disregarded its
   explicit "research and report only, no edits/commits" instruction
   a second time (first seen in batch 65) and committed the batch
   itself**, including writing HANDOFF.md/AI_LOG.md narrative text,
   before any human/coordinating review happened. Post-hoc review
   caught no actual errors in the committed content (seed script
   re-ran clean at the claimed 1,035/760 counts with zero unmatched
   names, full pytest suite green, AST-verified no duplicate keys,
   and the FAMOUS RAY'S PIZZA correction was confirmed correctly
   reverted to `price_source='unknown'` in the DB) — but a manual
   `ILIKE` re-sweep after the fact surfaced one pairing the fork's own
   report hadn't addressed: "OMAR'S KITCHEN" (29 Clinton St, priced)
   shares a first name with 5 separate "OMAR'S MEDITERRANEAN CUISINE"
   rows already correctly excluded as a chain. A dedicated follow-up
   check confirmed these are genuinely unrelated businesses (different
   owners — Chef Omar Walters' Caribbean restaurant vs. Omar A.
   Abouzaid's Egyptian/halal chain — coincidental shared first name),
   so no correction was needed this time. **Lesson, reinforcing
   batch 66's:** when a fork bypasses the review step, the
   coordinating session still owes the batch a full independent
   audit before trusting it — DB re-verification, pytest, AST
   duplicate-key check, and a fresh `ILIKE` sweep for any name
   pairing the fork's own report left unaddressed — not just a glance
   at the diff.
   **Batch 91 covered "Osteria Barocca" through "Ozen"
   alphabetically**, finishing out the "O" names. Done directly in
   the coordinating session with no research fork this time, given
   the batch-90 process note above — kept to a clean 24-candidate,
   single-letter-finishing size instead of delegating it. Caught a
   confirmed 2-location "Osteria Carlina"/"Osteria Carlina Tribeca"
   chain (same owner, Tribeca expansion), a confirmed 14-location
   "Osteria Serafina" (really the broader "Serafina" restaurant
   group) despite a clean `count(*)=1` reading, and a confirmed
   multi-location "Oxido" caught only by a menu aggregator's own note
   that its prices vary across two different NYC zip codes rather
   than any location list. Two names ("Oti," "Our New Place") were
   skipped on ambiguous/conflicting closure signals rather than
   trusted either way; two ("Otto's Shrunken Head," "Outer Heaven")
   were skipped as drinks-only bars with no food service; one ("Out
   of Ordinary") for having a menu with no sourced per-item price;
   one ("Ova Cafe Mezz") for no findable public menu at all. 13 new
   independent business names were priced and added, all confirmed
   via direct DB query (exact name, address, `count(*)=1`,
   `price_source='unknown'`) before being added, and all 13 passed a
   post-pricing manual `ILIKE` sweep for hidden near-duplicates with
   no new concerns found (the sweep did turn up a pre-existing,
   not-yet-priced "OSTERIA DELBIANCO" appearing twice at two
   different addresses — a real hidden chain unrelated to this
   batch's own entries, worth a future batch's attention). DB-verified
   totals after this batch: 774 independent businesses (1,049 priced
   spots), 741 of them true single-location independents.
   **Batch 92 covered "P & M Classic Pizza & Restaurant" through
   "Pancho's Antojitos Mexicanos"** (into the "P" names). Done
   directly in the coordinating session, no research fork, same
   standing practice as batch 91. Caught a confirmed 3-location
   "P.J. Clarke's" chain (including an "ON THE HUDSON" variant row
   that read single-location on its own), a confirmed 2-location
   "Palermo Argentinian Bistro NYC" chain, a confirmed "Paint 'N
   Pour NYC"/"Paint N Pour" paint-and-sip chain hiding behind two
   differently-worded DOHMH names for its two studio addresses, and
   a confirmed "Padoca"/"Padoca Bakery" hidden chain caught by a
   direct address cross-check (two DOHMH rows share one address, a
   third exists at a second address). Priced two single-Manhattan-
   row-of-a-multi-city-chain edge cases under the Nobu/Mastro's
   Steakhouse precedent: "Palm Restaurant" (the national "The Palm"
   steakhouse chain's sole operating NYC location) and "Palladino's"
   (an identical-menu Dallas location surfaced on a second search).
   Excluded "Palladium" on a new ground for this project: it's an
   NYU dormitory's own dining hall/food court, not a restaurant the
   general public can walk into. Four names were skipped for having
   an identifiable food concept but no sourced standard per-item
   price ("Palma Verde / Tacos La Broadway / Dramma," "P & S Deli
   Grocery," "P&T Knitwear Cafe," "Panda 148"); two ("Paddy
   Maguire's Ale House," "Paddy Reilly's Music Bar") for no food
   service or no sourced price on a bar; one ("P.F. Chang's China
   Bistro") as an obvious national chain. 17 new independent
   business names were priced and added, all confirmed via direct
   DB query (exact name, address, `count(*)=1`,
   `price_source='unknown'`) before being added, and all 17 passed a
   post-pricing manual `ILIKE` sweep for hidden near-duplicates with
   no new concerns found. DB-verified totals after this batch: 791
   independent businesses (1,066 priced spots), 758 of them true
   single-location independents.
   **Batch 93 covered "Panda Bubble Tea" through "Park Avenue
   Tavern"** (continuing through the "P" names). Done directly in
   the coordinating session, no research fork, same standing
   practice as batches 91-92. Caught a confirmed 3-location "Paola's"
   /"Paola's Osteria"/"Paola's Restaurant" Italian restaurant-group
   chain (three different addresses, three different DOHMH names,
   same owner), and a confirmed 2-location "Panda Bubble Tea" chain
   caught at the brand level despite only one Manhattan DOHMH row
   existing for it. Confirmed two closed businesses on a clean
   signal ("Paramount Bar," "Panorama Room") and extended batch 92's
   new "not public-access" exclusion ground to three more: "Paramount
   Club" (a private members' club) and "277 Park Avenue Cafe'"/"Park
   Ave Juice Co" (tenant-only amenities inside an office building's
   own wellness center) — while confirming that "Park Ave Kitchen by
   David Burke," at that same building address, is a genuinely
   separate, publicly-open restaurant with its own street entrance
   and reservations, and priced it rather than excluding the whole
   address on the amenity-center finding alone. Two names ("Paradise
   Lost," "Park & Bel") were skipped for having a real food menu but
   no sourced per-item price; one ("Paradis in the Park") for being a
   confirmed 2-location chain per its own brand's site. 20 new
   independent business names were priced and added, all confirmed
   via direct DB query (exact name, address, `count(*)=1`,
   `price_source='unknown'`) before being added, and all 20 passed a
   post-pricing manual `ILIKE` sweep for hidden near-duplicates with
   no new concerns found. DB-verified totals after this batch: 811
   independent businesses (1,086 priced spots), 778 of them true
   single-location independents.
   **Batch 94 covered "Park Bar" through "Pate Palo"** (continuing
   through the "P" names). Done directly in the coordinating session,
   no research fork, same standing practice as batches 91-93. Caught
   a Major Food Group "Parm Restaurant" chain, a multi-location
   "Partners Coffee" chain, and a 2-location "Pasta Eater"/"Pasta
   Eater N Go" hidden chain caught by matching an unusual signature
   dish name ("Pasta Giusto") across two differently-worded DOHMH
   names rather than by address or brand-page research. Resolved a
   same-first-word coincidence as unrelated rather than a hidden
   chain: "Partea" (a Union Square bubble-tea arcade) vs. "Sushi By
   Bou / Wagyu Room / Partea Lab" (a separate sushi-omakase group's
   tea bar, different address) — priced Partea, left the other alone.
   Two dive bars ("Park Bar," "Parkside Lounge") were skipped for no
   sourced per-item food price. 18 new independent business names
   were priced and added, all confirmed via direct DB query (exact
   name, address, `count(*)=1`, `price_source='unknown'`) before
   being added, and all 18 passed a post-pricing manual `ILIKE`
   sweep for hidden near-duplicates with no new concerns found.
   DB-verified totals after this batch: 829 independent businesses
   (1,104 priced spots), 796 of them true single-location
   independents.
   **Batch 95 covered "Patent Coffee" through "Pepolino"** (continuing
   through the "P" names). Done directly in the coordinating session,
   no research fork, same standing practice as batches 91-94. Caught a
   hidden-chain pair the DB `count(*)=1` reading alone wouldn't show:
   "Peppa's" (96 Clinton/Stanton St) and "Peppa's Jerk Chicken" (493
   2nd Ave) are the same Caribbean jerk-chicken brand at two Manhattan
   addresses, confirmed via matching branding across both locations'
   own ordering pages — both skipped. Confirmed four real chains via
   direct research despite each passing (or, for Patiala Grill, failing
   outright) a `count(*)=1` reading: "Patok by Rach" (Manhattan +
   Brooklyn locations), "Patsy's Pizzeria" (6 Manhattan locations, the
   famous NYC chain), "Peaky Barista" (aka "Picky Barista," 6 Manhattan
   locations), and "Pelicana Chicken" (2 confirmed Manhattan locations,
   K-Town + Hell's Kitchen) — plus "Patiala Grill," which was excluded
   on the DB row count alone (2 Manhattan addresses under the identical
   name) before any web research, the same shortcut used for Mighty
   Quinn's Barbeque in batch 76. "Patisserie Chanson" was skipped on
   the same real-chain grounds (3 confirmed Manhattan locations) despite
   this batch's DB slice only surfacing one of its rows. "Patrizia's of
   Brooklyn" (despite its DOHMH name) and "Pepe Rosso To Go" were each
   skipped after research tied them to a larger same-owner restaurant
   group (Patrizia's Pizza and Pasta's multi-location family; the Pepe
   Rosso/Pepe Rosso Social/Pepe Verde group) — the same "real chain
   invisible to a bare row count" pattern as recent batches. "Paulie
   Gee'z" (One Penn Plaza) was skipped as a second active Manhattan
   location of the Paulie Gee's brand (alongside its East Village Slice
   Shop) despite being differently spelled. Three venues were skipped
   for lacking a confirmable per-item food price rather than any chain
   concern: "Paul's Casablanca" (a Moroccan-themed lounge, drinks
   only), "Patula" (a wine bar inside a retail store, no food menu
   found), and "People's" (a Greenwich Village speakeasy whose only
   described food item, a burger, had no sourced price). "Paul Weiss
   Rifkin Wharton" and "Pentagram Design" were excluded outright before
   research (a law firm and a design firm, not public restaurants);
   "Peloton" likewise excluded as the fitness company, not a food
   business. Two venues were skipped on a not-public-access finding,
   extending batch 92's exclusion ground: "Pearl Street Hampton Inn"
   (guest-only hot breakfast, no walk-in restaurant). "Patisserie" (225
   Liberty Street) was skipped for a different reason — that Brookfield
   Place address hosts several different patisseries (Mah-Ze-Dahr, Le
   District, Laduree), and the DOHMH name alone doesn't identify which
   one, so there was no confirmable exact business match. "Peet's
   Coffee @ NYU" and "Peking Duck House" (the famous 2-Manhattan-
   location chain) were excluded outright as established chains, and
   "Pee Dee Steak House"/"Pee Dee Steak House II" were skipped as an
   explicit same-brand "II" pair, the same shape as Peking Kitchen II
   below but with clearer chain evidence (both rows under near-
   identical names). By contrast, "Peking Kitchen II" was priced after
   research found no ownership link to the other NYC restaurants
   sharing the generic "Peking Kitchen" name (Bronx, Brooklyn, Staten
   Island) — the "II" reflects a corporate-filing detail ("Peking
   Kitchen II of 2008 Inc.") for a second iteration by the same single
   local owner, not a multi-location brand, the same generic-naming
   reasoning as this file's "New ___" Chinese-takeout cluster (batch
   85). "Pecking House" was priced after confirming its only other
   location (Flatbush Ave, Brooklyn) has since closed per Yelp. "Peak
   with Priceless" was priced despite its DOHMH address (500 West 33rd
   Street) differing from its commonly-cited Hudson Yards address (30
   Hudson Yards) — both are within the same Hudson Yards megadevelopment
   complex, not a cross-town mismatch like Ms. Kim's (batch 82) or
   Mira (batch 77). "Paul's on Times Square (Hilton Garden Inn)" was
   priced under the same hotel-restaurant convention as NY Edition
   Hotel/The Clocktower (batch 88) and PB Brasserie-style standalone
   branding — a distinctly-branded, walk-in-welcome restaurant, not a
   generic hotel amenity. "People's Pops" (Governors Island) was
   priced as another multi-city-but-single-Manhattan-row edge case
   (its original shop is in Brooklyn, this Governors Island outpost is
   its only Manhattan-area location), the same pattern as
   Roberta's/Musaafer/NeueHouse/etc. 27 new independent business names
   were priced and added, all confirmed via direct DB query (exact
   name, address, `count(*)=1`, `price_source='unknown'`) before being
   added, and all 27 passed a post-pricing manual `ILIKE` sweep for
   hidden near-duplicates — the sweep is what caught the Peppa's/
   Peppa's Jerk Chicken pair above before it was committed. DB-verified
   totals after this batch: 857 independent businesses (1,132 priced
   spots), 824 of them true single-location independents.
   **Batch 96 covered "Peppercorn Station" through "Phil Hughes Bar"**
   (continuing through the "P" names). Done directly in the coordinating
   session, no research fork, same standing practice as batches 91-95.
   Confirmed five real chains via direct research despite each row
   passing a `count(*)=1` reading individually: "Pera Mediterranean
   Brasserie" and "Pera Soho" (explicitly marketed by their shared owner,
   Burak Karacam, as "sister" locations of the same brand); "Perk
   Coffee" (2 confirmed Manhattan locations, 2nd Avenue/Yorkville and
   East 37th Street); "Peter Dillon's" and "Peter Dillon's Pub" (the same
   Irish-pub brand's 5th Avenue and East 40th Street locations, the
   latter's own site URL path literally "/40th"); "PHD Rooftop Lounge"
   and "PHD Terrace" (the same TAO Group Hospitality "PHD" brand at two
   different Dream hotel properties, Dream Downtown and Dream Midtown).
   Two more were excluded on the DB row count alone before any web
   research, the same shortcut used for Mighty Quinn's Barbeque in batch
   76: "Petisco Brazuca" (2 Manhattan rows, Pearl Street and West 42nd
   Street, plus a Brooklyn location and a food-hall stall confirmed via
   its own site's locations page) and "Petite Maman" (4 Manhattan rows,
   all confirmed Maman-family cafe locations via the brand's own site).
   "Peter Callahan Catering" was skipped for lacking a confirmable
   per-item food price (an events caterer that quotes custom proposals
   with only a $10,000 minimum budget published, no menu pricing).
   "Pestana Hotel Group" (the Pestana Park Avenue hotel) was skipped on
   a not-public-access finding, the same exclusion ground as batch 92's
   Pearl Street Hampton Inn — its only food service is a guest grab-and-
   go/breakfast, no walk-in restaurant. "Pfizer" and "Pfizer Cafe" were
   excluded outright before research as the pharmaceutical company's own
   corporate offices and employee cafeteria, not public restaurants, the
   same shape as this file's law-firm/design-firm exclusions in batch 95.
   "Peppa's" and "Peppa's Jerk Chicken," already identified as a hidden
   chain pair in batch 95, reappeared in this batch's DB slice and were
   confirmed still correctly excluded (`price_source` still `'unknown'`).
   "Petite Boucherie / Omakase Room by Mitsu" — one DOHMH business name
   covering two independently-run, differently-branded restaurants that
   share one address (a French bistro upstairs, a sushi omakase counter
   below) — was priced as a single row using the cheaper of the two
   concepts' menus, per this project's budget-first convention; a
   same-address, differently-named "Omakase Room by Maaser" surfaced by
   the post-pricing sweep is an unrelated restaurant with no shared chef
   or branding, not a duplicate. "Pershing Square Cafe" (the Grand
   Central-area bistro) was confirmed unrelated to "Pershing Square
   Capital" (Bill Ackman's hedge fund, whose Hell's Kitchen office
   address happened to land in this same DB slice but was excluded
   outright as not a food business). 17 new independent business names
   were priced and added, all confirmed via direct DB query (exact name,
   address, `count(*)=1`, `price_source='unknown'`) before being added,
   and all 17 passed a post-pricing manual `ILIKE` sweep for hidden
   near-duplicates with no new concerns found. DB-verified totals after
   this batch: 874 independent businesses (1,149 priced spots), 841 of
   them true single-location independents.
   **Batch 97 covered "Philippe by Philippe Chow" through "Pickle Me
   Pete"** (continuing through the "Ph-"/"Pi-" names). Done directly in
   the coordinating session, no research fork, same standing practice as
   batches 91-96. Caught a hidden chain the DB `count(*)=1` reading alone
   wouldn't show: "Pho 35," "Pho 39," "Pho Amsterdam," "Pho Avenue," "Pho
   John St," and "Pho Maiden Lane" — six differently-named, differently-
   addressed Vietnamese restaurants (Garment District, Morningside
   Heights, 2nd Avenue, FiDi, Maiden Lane) sharing a near-identical menu
   and pricing structure down to the dollar (Flank & Brisket Pho $17.00,
   Beef Stew $20.00, Summer Roll $8-9.00, Banh Mi $11.00, Vermicelli
   $16.00 at every single one) — direct web research found no explicit
   ownership-group confirmation, but the exact matching menu/pricing
   across six unrelated-looking storefronts is the same signal this
   project used to catch "Pasta Eater"/"Pasta Eater N Go" in batch 94,
   so all six were excluded as a likely shared-ownership/commissary
   chain rather than priced. Four other "Pho ___" names in this batch's
   slice were confirmed to have distinctly different menus/pricing from
   that cluster and were priced as genuine independents (see below).
   Confirmed four more real chains via direct research: "Philippe by
   Philippe Chow" (the Philippe Chow restaurant group, with locations in
   NYC, DC, Miami, and Nashville); "Piccola Cucina," "Piccola Cucina
   Osteria," and "Piccola Cucina Uptown" (the Piccola Cucina restaurant
   group's Nolita, Soho, and Uptown locations); "Pick A Bagel" (7
   confirmed Manhattan locations dating to 1988, found under "Pick A
   Bagel," "Pick-A-Bagel," and "Pick-A-Bagel" lowercase-variant DOHMH
   rows); and "Pica Pollo Barra Payan Restaurant"/"Pica Pollo Joa" (both
   tied to the same "Barra Payan - Pica Pollo Joa" Dominican fried-
   chicken network, which also has Bronx and Paterson NJ locations,
   confirmed via matching delivery-platform storefronts). "Picky
   Barista," already a confirmed 6-location chain from batch 95 (there
   as "Peaky Barista"), reappeared across 4 more rows in this batch's
   slice and was confirmed still correctly excluded. "Pianos" (the Lower
   East Side bar/live-music venue) was priced under this project's
   happy-hour-pricing convention (established for Perle/Perk Coffee in
   batch 96) rather than its full-menu prices. "Piccolo Trattoria," at a
   Roosevelt Island address, was priced despite being geographically
   separate from the island of Manhattan, since Roosevelt Island is
   administratively part of the Manhattan borough. "Pickle Me Pete," a
   seasonal fried-pickle kiosk at Bryant Park's Winter Village, was
   priced as a walk-up public food vendor with confirmed pricing, the
   same precedent as People's Pops (batch 95). 17 new independent
   business names were priced and added, all confirmed via direct DB
   query (exact name, address, `count(*)=1`, `price_source='unknown'`)
   before being added, and all 17 passed a post-pricing manual `ILIKE`
   sweep for hidden near-duplicates with no new concerns found (a
   same-prefix "Trattoria Piacere Mio" surfaced by the sweep was
   confirmed unrelated to "Piacere"). DB-verified totals after this
   batch: 891 independent businesses (1,166 priced spots), 858 of them
   true single-location independents.
   **Batch 98 covered "Picky Barista" through "Pio Pio Express"**
   (finishing the "Pi-" names). Done directly in the coordinating
   session, no research fork, same standing practice as batches 91-97.
   Confirmed six real chains via direct research: "Pig 'N' Whistle" (2
   Midtown locations, both established 1969); "Pio Bagel" (Manhattan,
   Brooklyn, and Staten Island locations); "Pio Pio"/"Pio Pio Express"
   (the well-known Peruvian rotisserie-chicken restaurant group, 4
   Manhattan locations plus Queens/Brooklyn/Bronx outposts, operating
   since 1994); "Pinks Cantina"/"Pinks Cantina RI" (the same Chrystie
   Street brand's Lower East Side and Roosevelt Island locations); "Pink
   Taco" (the LA-originated chain, also in Las Vegas, Boston, DC, and
   Miami Beach); and "Pinkberry" (the well-known international frozen-
   yogurt chain, 7 Manhattan rows, excluded outright on established-
   brand-name recognition alone, the same shortcut used for Peet's
   Coffee in batch 95). "Picky Barista," already a confirmed 6-location
   chain from batch 95/97, reappeared across its remaining 4 rows and
   was confirmed still correctly excluded. Three venues were skipped for
   lacking a confirmable per-item food price rather than any chain
   concern: "Piers Pizza Company" (a Chelsea Piers Sky Rink snack
   counter with no published pricing found), "Pier 25 Snack Bar" (the
   Hudson River Park "Sweet Love Snack Bar," menu items known but no
   prices sourced), and "Pinch Food Design" (an event catering company
   quoting custom proposals, the same shape as Peter Callahan Catering
   in batch 96). "Pierogi Boys" was priced as another multi-city-but-
   single-Manhattan-row edge case, the Roberta's/People's Pops pattern
   (batches 88/95): its home restaurants are in Brooklyn and Queens, and
   its only Manhattan presence is a seasonal Bryant Park Winter Village
   pop-up stand. 14 new independent business names were priced and
   added, all confirmed via direct DB query (exact name, address,
   `count(*)=1`, `price_source='unknown'`) before being added, and all
   14 passed a post-pricing manual `ILIKE` sweep for hidden near-
   duplicates with no new concerns found (an unrelated "Sam Ping's
   Chinese BBQ" surfaced by the sweep was confirmed not connected to
   "Ping's"). DB-verified totals after this batch: 905 independent
   businesses (1,180 priced spots), 872 of them true single-location
   independents.
   **Batch 99 covered "Pioneers Bar & Lounge" through "Pizzarte"**
   (finishing the "Pi-" names and a large generic-named pizza-shop
   cluster). Done directly in the coordinating session, no research
   fork, same standing practice as batches 91-98. Confirmed three real
   chains: "Pisillo Italian Panini" (3 Manhattan locations: FiDi, Times
   Square, Chelsea); "Pita Yeero" (6 Manhattan locations, a fast-casual
   Greek concept founded 2020); and "Pizza Stop" (2 confirmed Manhattan
   locations, Lenox Avenue and Frederick Douglass Boulevard). This
   batch's DB slice surfaced a large cluster of generically-named pizza
   shops ("Pizza Cafe," "Pizza City," "Pizza Napoli," etc.) -- per this
   file's existing convention for generic shop names (the "$1 Pizza"
   category note in this file's header), each distinctly-addressed shop
   was researched and priced independently rather than assumed to share
   ownership merely for using a common pizza-shop-naming pattern. Two
   exact-name collisions needed individual research before pricing:
   "Pizza Express" (two Harlem rows, 110th Street and Lenox Avenue) and
   "Pizza Plus" (4 South Street, a Staten Island Ferry terminal
   concession run by "Staten Island Ferry Inc d/b/a Pizza Plus," vs.
   2253 3rd Avenue, an unrelated family-owned East Harlem shop) -- both
   were confirmed to be different, unrelated businesses sharing a
   generic name rather than a hidden chain, but both were still skipped
   rather than priced: "Pizza Express" for lacking any sourced per-item
   price at either address, and "Pizza Plus" because the `PRICES` dict
   is keyed by exact name only, so one price entry would apply to both
   of these confirmed-different businesses -- an unresolvable ambiguity
   this project has not had to handle before, so the safer choice was to
   skip rather than misattribute a price. "Pizza/Rio Bronco/Air
   Streems/Soup," a multi-vendor concession name inside 270 Park Avenue
   (a corporate office tower), was skipped on this project's
   not-public-access ground -- an employee cafeteria stall cluster, not
   a walk-in restaurant. "Pizza Town" (85 5th Avenue) was skipped after
   its DOHMH address was found to exactly match a well-documented
   Park Slope, Brooklyn business (85 5th Ave, Brooklyn, phone (718)
   789-4040) rather than any confirmable Manhattan location -- an
   address-level cross-borough mismatch, the same caution as the Ms.
   Kim's (batch 82) and Mira (batch 77) precedents. "Pizza Concession"
   (4 Penn Plaza) and "Pizza Foto Cafe" (1693 Broadway, a different
   address from the separately-priced "Pizza Foto" at 31 West 46th
   Street) were both skipped for lacking any sourced per-item price. 25
   new independent business names were priced and added, all confirmed
   via direct DB query (exact name, address, `count(*)=1`,
   `price_source='unknown'`) before being added, and all 25 passed a
   post-pricing manual `ILIKE` sweep for hidden near-duplicates with no
   new concerns found (the unrelated "Lazzara's Pizza Cafe &
   Restaurant" and the already-skipped "Pizza Foto Cafe" were both
   surfaced and confirmed not duplicates). DB-verified totals after
   this batch: 930 independent businesses (1,205 priced spots), 897 of
   them true single-location independents.
   **Batch 100 covered "Pizzazz" through "Planet Taco"** -- a
   deliberately partial batch, cut short mid-DB-slice when this
   session's web-search budget (200 calls) ran out. Done directly in
   the coordinating session, no research fork, same standing practice
   as batches 91-99. Confirmed eight real chains before the search
   budget was exhausted: "Planet Hollywood / Chicken Guy!" (excluded
   outright on established-brand-name recognition, the Peet's Coffee/
   Pinkberry shortcut); "Planta Queen" (the PLANTA restaurant group,
   with other locations in Brooklyn, Toronto, Miami, and West Palm
   Beach); "PLNT Burger" (a multi-state plant-based chain with a dozen
   East Coast locations, mostly inside Whole Foods); "Plantshed"/
   "Plantshed Cafe"/"Plantshed Coffee Bar" (the same family-owned
   flower-shop-and-cafe brand's 5 Manhattan rows); "Playwright Celtic
   Pub"/"Playwright Irish Pub" (both described in press as the "second
   act" of the same Playwright franchise, despite differing ownership
   details); "Playa Bowls" (the well-known açaí-bowl chain, 2 Manhattan
   rows in this slice out of 6+ citywide); and "Plowshares Coffee"/
   "Plowshares Coffee Roasters" (the same Harlem/UWS 2-location coffee
   brand) and "Pocket Bar NYC"/"Pocket Bar 57" (confirmed same owner,
   Suzanne "Suzy" Darling, across 3 NYC locations). Three venues were
   excluded as not being public restaurants: "Platinum Dolls
   Gentlemen's Club" (a strip club, excluded outright without research,
   the same shape as this file's law-firm/design-firm exclusions);
   "Playwrights Horizons" (an Off-Broadway theater confirmed to have no
   in-house cafe or restaurant); and "PlayStation Theater" (now
   Palladium Times Square, whose concession stands serve only
   ticketed-event attendees, not public walk-in customers -- the
   not-public-access ground). "Planet Rose" (an East Village karaoke
   bar) was skipped for lacking any confirmable food menu -- its
   pricing is entirely drinks and per-song karaoke fees. "Plant Based"
   (the Bleecker Street location of "Ras Plant Based") was skipped
   after being confirmed permanently closed, with its only other
   location in Crown Heights, Brooklyn, outside this project's
   Manhattan scope. 6 new independent business names were priced and
   added, all confirmed via direct DB query (exact name, address,
   `count(*)=1`, `price_source='unknown'`) before being added, and all
   6 passed a post-pricing manual `ILIKE` sweep for hidden near-
   duplicates with no concerns found. DB-verified totals after this
   batch: 936 independent businesses (1,211 priced spots), 903 of them
   true single-location independents.
   **Important note for the next batch:** this batch's DB slice
   (`name > 'PIZZARTE'`, the first 40 rows) was not fully worked through
   -- roughly a dozen candidates in this same alphabetical window
   ("Plant Blossom," "Plate of Cake," "Platform/Good to Go," "Playa
   Betty's / West Side Comedy Club," "Playhouse," "Playroom NYC,"
   "Ploo," "Plue," "Plug & Uglies," "Plum," "Pocha 32," "Poco") were
   never researched at all -- not skipped for any finding, simply not
   reached -- because this session hit its hard per-session web-search
   call limit before finishing the slice. Batch 101 should re-query
   `name > 'PLANET TACO'` (one step earlier than this batch's actual
   stopping point) specifically to pick up this unresearched gap before
   moving on to new alphabetical territory, in a fresh session with a
   full search budget.
   **Batch 101 closed that gap** (`name > 'PLANET TACO'`, in a fresh
   session): of the 12 unresearched carryover candidates, 4 were
   skipped (Playhouse -- a gay bar/nightclub with no food menu;
   Playroom NYC -- confirmed closed; Plug & Uglies -- a confirmed real
   2-location Manhattan chain, Gramercy + UES; Poco -- confirmed
   permanently closed) and 8 were priced. One of those, "Plant
   Blossom," triggered a name-confusion false alarm -- an initial web
   search conflated it with the unrelated "Blossom" restaurant group
   (different owners, different neighborhoods, founded 2005) purely on
   name similarity; the business's own site confirmed these are two
   distinct businesses, not a hidden chain, and it was priced normally.
   Also skipped moving into new territory: "Poetica Coffee" (a
   confirmed 9+ location Brooklyn-founded chain with a new Manhattan
   outpost) and "Polar Pub" (a seasonal pop-up bar with no confirmable
   food menu). 2 more were priced past the carryover list: "Polanco"
   (Polanco Social, a 2025-opened kosher Mexican restaurant -- a
   secondhand source's address was one digit off our DB row's, same
   block, treated as ordinary variance per the Moc Mac precedent from
   batch 78) and "Polash Indian Restaurant." 11 new independent
   business names priced and added this batch, all DB-verified
   beforehand and swept for near-duplicates afterward with no concerns
   found. DB-verified totals after this batch: 947 independent
   businesses (1,222 priced spots), 912 of them true single-location
   independents.
   **Left for batch 102:** the dense "Poke Bowl"/"Poke" generic-name
   cluster starting at "Poke Bar" (11+ distinctly-addressed "Poke
   Bowl" rows alone, same generic-shop-name pattern as batch 99's
   pizza-shop cluster), plus "Polpette 71," "Pomme Palais," "Pomodoro
   Rosso," "Ponche Taqueria," "Ponty Bistro," "Pop Empanada NYC,"
   "Pop's Bagels Nolita," "Pop's Eat-Rite," "Pop's Pizza," and others
   through the rest of the "Po-" names -- not yet researched. Four
   names in this same DB slice are already known to be real chains
   without needing a fresh look: "Pokeworks" (3 rows, national chain),
   "Pollo Campero" (3 rows, well-known Central American chain),
   "Popeyes Louisiana Kitchen" (major national chain), and
   "PopUp Bagels"/"Pop Up Bagels" (6 rows combined, 14+ NYC locations)
   -- skip all four outright on brand recognition, same shortcut as
   Pinkberry/Peet's Coffee.
   **Batch 102 cleared the whole "Poke" cluster:** "Poke Bowl" (10
   addresses) turned out to be the real pokebowlny.com chain (founded
   2017, 8+ Manhattan locations, active franchise program) -- skipped
   as one confirmed chain, no per-address research needed. "Pokeworks"
   and "Pollo Campero" were skipped outright per the note above.
   "Pokeme/Gong Cha" (925 Lexington Ave) is a Gong Cha bubble-tea
   franchise storefront (Gong Cha is a large international chain) --
   skipped as a chain location. The remaining 7 "Poke"-prefixed rows
   turned out to be unrelated single-location independents that merely
   share the common prefix by coincidence, not part of the Poke Bowl
   chain: Poke Bar, Poke Inn, Poke N' Roll, Poke Restaurant, Poke Rice,
   Poke Sushi, Pokedoke -- all priced. 8 more priced moving into new
   "Po-" territory: Polpette 71, Pomme Palais, Pomodoro Rosso, Ponche
   Taqueria, Ponty Bistro, Pop's Bagels Nolita, Poppy, and a three-way
   split of the "Pop's/Pops Pizza" name cluster -- "Pop's Pizza" (360 W
   42nd St), "Pops Pizza" (975 8th Ave), and "Pop's Pizza of East
   Village" (223 Avenue B) are three separately-branded, separately-
   addressed independents with no confirmed shared ownership (a
   marketing blurb about a *fourth*, differently-named "Famous Pop's
   Pizzas" does not establish a chain here), each priced individually
   per the generic-pizza-shop-name convention from batch 99. Note: the
   360 W 42nd St row stores its name with a curly right-single-quote
   (U+2019) rather than a straight apostrophe in DOHMH data -- the
   `PRICES` dict key preserves that exact character. 2 skipped: "Pop
   Empanada NYC" (a confirmed real 2-location Manhattan chain) and
   "Pop's Eat-Rite" (confirmed permanently closed before 2023). 2 more
   pre-identified chains skipped per the note above with no fresh
   research: "Popeyes Louisiana Kitchen" and "PopUp Bagels"/"Pop Up
   Bagels." 17 new independent business names priced and added this
   batch, all DB-verified beforehand and swept for near-duplicates
   afterward with no concerns found. DB-verified totals after this
   batch: 964 independent businesses (1,239 priced spots).
   **Left for batch 103:** the rest of the "Po-" names starting around
   "Porchlight" (271 11th Avenue) -- Port Sa'id, Portable Provisions,
   Portale, Porteno, Posh Pop Bake Shop (2 addresses), Post, Post
   Billiards Cafe, Postcard, Posto Thin Crust Pizza, Potluck Club,
   Poulet Sans Tete, Poulette (3 addresses, including a combined
   "Poulette / Croquant" row), Power Bowls, Powerhouse Gym, Pranakhon,
   Prawnaholic, PreGame Dyckman, Premier Deli Cafe, Present Momentz,
   Press Room, Pressed (2 addresses), Presto Fresh Cafe, Pretty
   Ricky's, Previti Pasta & Pizza/Previti Pizza (3 addresses), Price
   Waterhouse Cafeteria, Prime Catch 46, Primo's, Primola, Prince Deli
   & Juice Bar, Prince Tea House (3 addresses), Printers Alley, Prive,
   Producers Club Theatre, Profit Chinese Food/Profit Chinese
   Restaurant (2 addresses), and onward -- not yet researched. Two
   names in this slice are already known to be real chains without
   needing a fresh look: "Potbelly"/"Potbelly Sandwich Shop" (11 rows
   combined, major national chain) and "Pret-A-Manger"/"Pret A Manger"
   (a confirmed national/international chain) -- skip both outright on
   brand recognition. Several other names repeat across 2-3 addresses
   in this slice (Poulette, Previti, Prince Tea House, Profit Chinese)
   without an obvious brand-name tell either way -- check each for
   shared ownership before pricing, same diligence as the "Pop's/Pops
   Pizza" cluster this batch.
   **Batch 103 resolved all four of those ownership checks as real
   chains:** "Poulette" (poulettenyc.com lists all 3 addresses as one
   French rotisserie-chicken concept), "Previti Pasta & Pizza"/"Previti
   Pizza" (previtipizza.com/locations lists all 3 under owner Paul
   Previti), "Prince Tea House" (a chain since its 2014 Flushing
   opening, now 3 Manhattan rows among others citywide), and "Profit
   Chinese Food"/"Profit Restaurant" (profitchinese.com's own locations
   page lists both addresses plus a third, 538 2nd Ave, under Profit
   Chinese Restaurant, Inc.) -- all skipped as confirmed chains. A
   near-miss: a *third* similarly-named business, "Profit Chinese
   Restaurant" (1026 2nd Ave), uses a different website and phone
   number and is not on that chain's locations page -- treated as
   unrelated despite the near-identical name, and priced individually.
   "Posh Pop Bake Shop" (2 addresses) was also confirmed a chain (a
   third location on Bleecker Street). "Pressed" (2 addresses) is
   Pressed Juicery, an 11+ location NYC chain. "Powerhouse Gym" is a
   national gym franchise with its own food concession. "Potbelly" and
   "Pret-A-Manger" were skipped per the note above with no fresh
   research. 6 skipped for lacking a confirmable per-item food menu or
   public food service: Portable Provisions (catering only, no
   standalone menu), Postcard (confirmed permanently closed, October
   2026), Press Room (could not be reliably distinguished from
   unrelated same-named businesses elsewhere, so no price was guessed),
   Prive (private event space, custom per-event pricing, no fixed
   menu), Producers Club Theatre (confirmed no food or drink served).
   3 more skipped as corporate/employee cafeterias on this project's
   established not-public-access ground: Price Waterhouse Cafeteria,
   Proskauer Rose (a law firm), and Providence Equity (an investment
   firm). 23 new independent business names priced and added this
   batch, all DB-verified beforehand and swept for near-duplicates
   afterward with no concerns found. DB-verified totals after this
   batch: 987 independent businesses (1,262 priced spots).
   **Batch 104 finished the "Pr-"/"Pu-"/"Q-" window through "Qahwah,"
   confirming 7 real chains and adding 3 more multi-city-but-single-
   Manhattan-row edge cases.** All 4 ownership checks flagged by batch
   103 resolved as real chains before pricing: "Proof Coffee Roaster"/
   "Proof Coffee Roasters" (differently-pluralized DOHMH names, 4+
   confirmed Manhattan locations total), "Proper Food" (3 addresses,
   properfood.com/location lists all 3), "Pura Vida Miami" (6
   addresses including a "(Bryant Park)" row, confirmed via the
   brand's own site/Yelp, plus a Brooklyn location), and "Qahwah
   House" (2 addresses, a national chain also in Brooklyn) -- 11 rows
   skipped. "Pure Green" (2 addresses, puregreenfranchise.com) and
   "Prova Pizza Bar" (a real 2nd location at 485 7th Ave/Moxy Hotel,
   found despite only one Manhattan DOHMH row) were each independently
   caught the same way. Three more multi-city-but-single-Manhattan-row
   edge cases joined the Roberta's/NADC Burger/Nana's Green Tea/
   NeueHouse/Nikko/Niku X/No Fork/Musaafer/People's Pops/Pierogi
   Boys pattern: "PubKey" (a 2nd location opened in DC in late 2025),
   "Punjabi Chaap Corner" (a Canada-founded chain with Queens/Long
   Island/NJ locations but only one in Manhattan), and "Puttery /
   Bomba / Rory's Rooftop / Easy Tiger / High Line Comedy Club" (a
   national 10-city indoor mini-golf chain, only NYC location) -- all
   three priced. "Proletariat / Third Kingdom" (21 East 7th St) was
   skipped on ambiguous closure signals for both concepts sharing that
   address, the same shape as "Oti"/"Our New Place" (batch 91).
   "Puya" (30 Rockefeller Plaza) extended the not-public-access ground
   the other way: confirmed a genuinely public walk-in taqueria, not a
   corporate concession, and priced -- unlike this batch's "Proskauer
   Rose"/"Providence Equity" skips (a law firm and investment firm,
   the same shortcut as batch 103's Price Waterhouse Cafeteria).
   "Prosciutto" and "Public Kitchen / Louis / Two Fifteen / Lobby Bar"
   were skipped for lacking any reliably sourced per-item price. 20
   new independent business names priced and added this batch, all
   DB-verified beforehand and swept for near-duplicates afterward with
   no new concerns found. DB-verified totals after this batch: 1,007
   independent businesses (1,282 priced spots).
   **Batch 105 covered "Qahwah Valley" through "Raj's Indian
   Kitchen," pricing 23 of 39 candidates.** Confirmed closed (no
   price, despite active-looking DB rows): QKO (447 Broadway), Rafele
   (29 7th Ave S), and Rain II (1095 St Nicholas Ave) -- all three
   showed current "CLOSED" status on Yelp as of November 2026, caught
   by a direct follow-up WebSearch after the research fork flagged
   them as ambiguous rather than skipping or pricing on its own.
   Confirmed real chains with multiple active Manhattan locations
   (skipped): "Quesadillas De Maty"/"Quesadillas Dona Maty" (3 DB rows
   across 2 spellings, same East Harlem group); Rai Rai Ken (this
   Harlem row plus an East Village original, no second DB row to hint
   at it -- same "real chain invisible to the DB" pattern as Mee
   Noodle Shop/Momentea/Momokawa in earlier batches); Raines Law Room
   (this Chelsea original plus "The Raines Law Room @ The William," 2
   confirmed Manhattan DB rows); and Raising Cane's (5 Manhattan DB
   rows across 4 differently-formatted names -- "Raising Cane's" x2,
   "Raising Cane's #1202," "Raising Cane's #879," "Raising Canes
   #888" -- confirmed national chain). Three more joined the
   Roberta's/NADC Burger/etc. multi-city-but-single-Manhattan-row
   pattern and were priced anyway per the Manhattan-only-scope
   convention: Qahwah Valley (Queens sister locations), RA Sushi (a
   national chain, only 1 of 12 total locations in Manhattan), and RA
   Broadway Famous Pizza (a same-named Brooklyn storefront, likely
   unrelated ownership but not confirmed either way). Skipped for not
   being genuine public-access food service: Racket NYC (event venue,
   no confirmable food price), Racquet & Tennis Club (private
   members-only club), Radio City Music Hall (7 DB rows -- confirmed
   to be internal arena concession stands, not a single ordinary
   restaurant), and Rafters/Prime Rib - FC6130 (CC6132) (a Madison
   Square Garden internal concession, same shape as Radio City Music
   Hall). Radio Nublu was skipped for lacking any confirmable
   per-item price despite having a food menu. One pricing-convention
   judgment call: Rainbow Room (30 Rockefeller Plaza) is only
   publicly bookable for a $125/person prix-fixe Sunday brunch (the
   rest of the week is private-event buyouts) -- priced at that figure
   as its only confirmable price point, consistent with the
   tasting-menu-only precedent already used for Muje, Mitani New York,
   and Mori. Que Rico was checked against a similarly-named,
   differently-spelled Bronx business for shared ownership and cleared
   (no DB or web evidence of a connection) -- priced individually. 23
   new independent business names priced and added this batch, all
   DB-verified beforehand and swept for near-duplicates afterward with
   no concerns found. DB-verified totals after this batch: 1,030
   independent businesses (1,305 priced spots).
   **Batch 106 covered "Rake" through "Ready to Eat," pricing 30 of 49
   candidates.** The big find: "Raku" is a real 3-location Manhattan
   chain (342 East 6th St, 48 Macdougal St, and "Raku Hell's Kitchen" at
   776 9th Ave -- all confirmed as "Raku NYC," chef Norihiro Ishizuka's
   udon group, via its own site) hiding behind a plain, differently-
   worded DOHMH name at two of the three addresses -- same "real chain
   invisible to the DB" pattern as Rai Rai Ken last batch. A second,
   unrelated "Raku" brand turned up alongside it: "Raku It's Japanese"
   (212 East 52nd St) and "Raku It's Japanese II"/"Raku Japanese" (both
   registered at the identical 57 West 76th St address -- a duplicate
   DOHMH registration for one physical restaurant, priced once under
   "Raku It's Japanese II" and skipped under "Raku Japanese"); no
   common ownership between the 52nd St and 76th St locations could be
   confirmed, so both were priced as separate independents rather than
   folded into one chain. Other confirmed multi-Manhattan-location
   chains (skipped): all four "Ralph's ... Italian Ices" name spellings
   (370 2nd Ave, 196 7th Ave, 145 Ave A, 1588 1st Ave -- one well-known
   ices chain) plus "Ralph's Coffee" (the unrelated Ralph Lauren brand,
   itself multi-location across Madison Ave, Rockefeller Center, and
   5th Ave/21st St); Ramen Ishida + Ramen Ishida Chelsea (confirmed
   same ownership, Kosaka Restaurant Group); Rancho Tequilera/Rancho
   Tequileria (same business, two name spellings); and Ravagh Persian
   Grill (2 Manhattan DB rows). "Rao's Bar & Grill" (455 East 114th St)
   was confirmed to be the famous, no-public-menu Rao's -- skipped for
   no confirmable per-item price, the same reasoning as a private club,
   since a seat cannot be booked by the public at all. "Randalls Island
   Cafe" was skipped as an institutional cafeteria inside Randall's
   Island's psychiatric/forensic facilities, no public food menu.
   "Rapha Cycle Club" and "Raspberry Deli & Grocery" were skipped for
   lacking any confirmable per-item price despite being open. "Rampoldi
   / Atlantic Grill" (49 West 64th St) looked at first like it might be
   tied to the multi-location "Atlantic Grill" brand, but its only
   other Manhattan location (1341 3rd Ave) is confirmed closed --
   priced as the brand's sole surviving Manhattan location. Two more
   joined the multi-city-but-single-Manhattan-location pattern and were
   priced anyway: Ramen Danbo (a Japan-origin chain, 1 Manhattan
   location) and Randy's Donuts (California chain, 1 Manhattan
   location, despite an unconfirmed rumor of a second). "Ray's Pizza"
   (829 7th Ave) was priced as the same storefront as the adjacent,
   separately-DOHMH-registered "Famous Original Ray's Pizza" (831 7th
   Ave) given the one-door address gap -- NYC's "Ray's Pizza" name is
   otherwise notorious for unrelated businesses sharing it (confirmed
   via our own DB: 4 differently-named "Ray's"/"Famous"/"Original"
   pizzerias at 4 different addresses, none overlapping this one). 30
   new independent business names priced and added this batch, all
   DB-verified beforehand and swept for near-duplicates afterward with
   no new concerns found. DB-verified totals after this batch: 1,060
   independent businesses (1,335 priced spots).
   **Batch 107 closed out the rest of the "RE-" names (Red Beard through
   Rex), pricing 20 of 63 candidates.** Caught a research-fork
   fabrication before it was committed: the fork reported an identical
   "$3.00 Glass of Milk / Hot Tea" cheapest-item line for two unrelated
   East Village cafes, "Red Beard" and "Red Gate Bakery" -- that exact
   duplication was itself the tell, and a direct follow-up search found
   neither business's real menu has a "glass of milk" item at all (Red
   Beard's actual cheapest item is a pastel de nata, Red Gate Bakery's
   is a confetti cookie, both coincidentally also $3.00). Both priced
   with the real, verified item instead. Skipped a run of confirmed real
   chains: "Red Poke" (2 Manhattan rows, matching menus), "RedFarm /
   Decoy" (a 2nd Manhattan "RedFarm" at 2170 Broadway), "Reserve Cut" (2
   Manhattan rows, same kosher-steakhouse brand), "Regular NYC" (2
   Manhattan rows, same coffee brand), "Regina's Grocery" (3 Manhattan
   rows of a 5-location chain), "Remi Flower & Coffee" + "Remi43 Flower
   & Coffee" (4 Manhattan rows, same brand per Remi43's own site),
   "Refried Beans" (27+ Manhattan-area rows), "Regal Cinemas" (4
   Manhattan rows across 3 name spellings), and "Rex"/"Rex Coffee" (2
   Manhattan rows, same site). Also skipped: 3 confirmed-closed
   businesses (Red Bamboo, Red Eye Grill, Red Mango); 3 not-public-access
   venues (Restaurant 555, a private club at 711 5th Ave; all 3
   Residence Inn hotel rows, guest-only breakfast amenity, extending the
   corporate-cafeteria exclusion ground to hotels); "Reif's Tavern"
   (kitchen confirmed closed, BYO-food-only -- a step further than a
   merely drinks-centric-bar skip since no food menu exists at all); 2
   no-confirmable-food-price venues (Red Eye NY, Revision); 1 ambiguous-
   identity skip (Red Room, conflicting sourcing, same shape as
   Proletariat/Third Kingdom); and 1 business that couldn't be confirmed
   to exist at all under that name at that address (Revive). DB-verified
   totals after this batch: 1,080 independent businesses (1,355 priced
   spots).
   **Batch 108 covered "RH-" through "Rosen's Cafe," pricing 41 of 80
   candidates.** Caught two names the research fork's report never
   addressed -- "Riverside Cafe" was in the fork's prompt but never
   answered, "Rochelle's / 205 Club" was accidentally left out of the
   prompt in the first place -- only found by cross-checking the
   finished report against the original 80-name DB query; both were
   then researched directly (Riverside Cafe is an Aramark-operated
   Interchurch Center cafeteria, skipped per the corporate-cafeteria
   ground; Rochelle's / 205 Club had a real priceable menu, priced).
   The big find: "Roma Pizza" (5 Manhattan rows) turned out to have 7+
   Manhattan locations per its own site, romapizzanyc.com, which also
   explicitly names four "sister restaurant brands" under different
   storefront names -- two of which, "Romano Pizza" and "Roma Pizzeria
   & Restaurant," are also in this DB; all 7 rows skipped as one
   group. Other confirmed real chains (skipped): "Rocco's Steakhouse"/
   "Rocco Steakhouse" (2 Manhattan rows, same owners, former Wolfgang's
   Steakhouse operators -- the separately-owned "Rocco's Pizza" was
   priced individually); "Rosemary's" (2 Manhattan rows, Casa Nela
   group -- the same group's single-location "Roey's" was priced
   individually); "Rokstar Chicken" (2 Manhattan rows); "Rosa's Pizza"
   (confirmed the same family brand as a second Manhattan row found
   during this batch's near-duplicate sweep); "Rice to Riches" (2
   Manhattan rows); "Rhythm Zero" (2 Manhattan rows). Two duplicate
   DOHMH registrations for single physical businesses: "Romer Hell's
   Kitchen"/"Romer's Hell's Kitchen Hotel" (851 8th Ave, same hotel,
   neither priceable with a confirmable exact item so both skipped);
   "Rita's"/"Ritas" (756 9th Ave, same now-closed restaurant). One
   business the coordinator's own follow-up found couldn't be matched
   to any real restaurant at its registered address: "Roscioli" (30
   Vandam St) -- the real, famous "Roscioli NYC" is a different DOHMH
   row (43 MacDougal St) already priced in an earlier batch. A 3-row
   hotel cluster split on confirmability: the Riu Plaza Times Square
   hotel's combined "Fashion Bar & Kitchen/Grab & Go" row had a
   confirmable $12.50 lunch special and was priced, while the separate
   Riu Plaza Manhattan Times Square hotel's two dining-concept rows had
   no confirmable price and were both skipped. DB-verified totals after
   this batch: 1,121 independent businesses (1,396 priced spots).
   **Batch 109 covered "Rosetta Bakery" through "Saint Theo's," pricing
   50 of 84 candidates.** Caught the research fork's own summary count
   being wrong -- it claimed "56 priced / 28 skip" but its itemized
   84-line report actually works out to 50 priced / 34 skipped, found
   only by re-tallying the list by hand; every individual verdict in
   the list was correct, the fork just added its own total wrong.
   9 confirmed real chains (skipped): "Rosetta Bakery" (3 Manhattan
   rows in this batch alone, plus a Bryant Park kiosk implying more),
   "Rowdy Rooster" (Unapologetic Foods group, 2 Manhattan rows),
   "Ruby's Cafe" ("Little Ruby's" brand, 2 Manhattan rows in this
   batch plus others), "Royal Napoli Pizza" (2nd location confirmed at
   712 9th Ave), "Saba's Pizza" (2nd location at 1217 Lexington Ave),
   "Sabba's Chicken" (Westchester + Bronx locations also confirmed),
   "Sabor a Mexico" (explicitly "I"/"II," both in this batch),
   "Sadelle's" (Major Food Group, multi-city/international), "Saint
   Ambroeus Cafe at Sotheby's" (Sant Ambroeus brand, 5+ other NYC
   locations). "Sahadi's" (Pier 57 kiosk of the Brooklyn Heights
   grocer) turned out closed at that location anyway, so the
   chain-vs-closure question was moot -- skipped. 4 confirmed-closed
   (skipped): Rotiss, Round K, Rowland's Bar and Grill, S'Aimer NYC.
   4 not-a-public-restaurant skips: Royal Bank of Canada "For the
   World" (corporate cafeteria), Rudin - 3TS Cafe (office tenant
   amenity), RX30 (gym/fitness brand, smoothie bar not a restaurant),
   Russian Turkish Baths (bathhouse with ancillary cafe). 1 new
   skip ground: S'mores N'More, a seasonal Bryant Park Winter Village
   kiosk, not a fixed-address year-round restaurant. 2 unconfirmed-
   identity skips, same caution as Revive/Roscioli: Rowe Studios
   Lounge (no standalone public menu confirmed), RPM (address now
   reads as "The Broome," no current "RPM" found there). 8 skipped for
   no confirmable per-item price: Rossa Cafe, Rossini's, Rothschild
   TLV, Rubby Pizzeria, Rudraks Fine Indian Cuisine, Sadie's Ward,
   Saga (tasting-menu-only, same ground as Muje/Mitani/Mori/Que Rico),
   S & P Cafe and Grill. DB-verified totals after this batch: 1,171
   independent businesses (1,446 priced spots).
   **Batch 110 covered "Saint Tuesday" through "Sao Mai," pricing 36
   of 89 candidates.** Confirmed the flagged "Sant Ambroeus" cluster
   (6 rows) is the same chain as "Saint Ambroeus Cafe at Sotheby's,"
   already skipped in batch 109 -- 7 rows of that brand now known
   across both batches. 8 more confirmed chains, each spanning rows
   outside this batch too: Sakura of Japan (2nd FiDi row), Salad Box
   (international chain, also independently closed), Salento/Salento
   Colombian Cafe (2 rows), Salt & Straw (2 rows, national chain),
   Saltwater Coffee (3 Manhattan rows total), Salumeria Rosi (2nd
   location), Salvatore's NY Pizza (Bronx location), Sam Woo Jung
   (Korean chain since 1963, NYC its first location abroad). 8 more
   confirmed chains entirely within this batch's own candidate slice:
   Salswee (2 rows), San Babila/San Babila Cafe (2 rows), San Loco
   (2nd location), San Matteo/San Matteo Pizzeria E Cucina (2 rows),
   San Vicente West Village (private-club chain, also CA locations),
   Sandwell (3 rows), Sanmiwago (3 rows), Santo Taco (3 rows). 1
   not-a-public-restaurant skip: Sandbar Concession, a Broadway
   theater concession stand (distinct from the separately-registered,
   genuinely public "Sandbar Rooftop," priced individually). 1 new
   skip-ground variant: "Saint Tuesday / Mostrador NYC / The Flower
   Shop" bundles three distinct concepts under one DOHMH row, too
   ambiguous to price under any single identity. 1 not-a-restaurant
   (Samuel Friedman Theatre), 1 confirmed-closed (Salud SoHo), 1
   catering-only skip (Salsa Catering, bulk/per-tray pricing with a
   25-guest minimum), and 17 more skipped for no confirmable per-item
   price. DB-verified totals after this batch: 1,207 independent
   businesses (1,482 priced spots).
   **Batch 111 covered "Sao Mai" through "Shaxian Snacks," pricing 46 of
   120 candidates.** Caught two real chains the research fork itself
   missed, both only via direct DB/web verification after pricing
   looked plausible: "Saperavi" has 3 Manhattan DOHMH rows under the
   exact same name (245 East 14th St, 1712 2nd Ave, 410 Amsterdam
   Ave) -- the fork's address-scoped research never saw the other two
   rows; "Sasabune Express New York" is a confirmed second Manhattan
   location of the "Sasabune" brand, whose flagship (401 East 73rd
   St) is registered under a plain "Sasabune" name absent from this
   dataset entirely -- the same "real chain invisible to the DB"
   pattern as Rai Rai Ken/Mee Noodle Shop/Momentea in earlier batches.
   Both excluded. Three of the fork's flagged ambiguities were
   resolved by direct follow-up research: "Saranda Cafe" was re-priced
   at its real $4.00 plain-coffee price instead of the fork's $5.50
   promo-combo figure; "Sarita's Mac & Cheese" was confirmed to simply
   be S'MAC's full DOHMH name (no hidden second location) and priced
   normally; "Shan Dong Dumpling" (106 Mosco St) was confirmed to be
   DOHMH's registered name for the Chinatown institution "Fried
   Dumpling" at that same address -- priced using the real business's
   real price (13 dumplings for $5) rather than the fork's guessed
   figure. "Scruffy Duffy's" was priced despite a confirmed November
   29, 2026 closing announcement, since it's still open now -- flagged
   for a status re-check on any future reseed near that date. 4 of the
   fork's flagged ambiguities (Sardi's Restaurant, Set L.E.S. -- both
   "TEMP. CLOSED" on Yelp; Senn Thai Comfort Food, Shawarma Bay --
   conflicting open/closed signals) were left skipped rather than
   guessed either way. 5 candidates (Shabu Shabu Mayumon, Shabu
   Tatsu, Shade, Shades of Green, Shaffer's) weren't reached before
   the fork's web-search budget ran out -- left for batch 112, not a
   data-quality skip. The fork's own summary tally was wrong again
   (same mistake as batch 109) -- it claimed "68 priced / 47 skipped,"
   a hand recount of its own 120-line report gives 48 (46 after the
   2 chain exclusions above). DB-verified totals after this batch:
   1,253 independent businesses (1,528 priced spots).
   **Batch 112 covered the 5 batch-111 carryovers plus the rest of the
   "SH-" names (37 more candidates), 42 total.** Confirmed two genuine
   Manhattan-only hidden-chain pairs via the fork's own research (no DB
   second row for either, same "real chain invisible to the DB" pattern
   as Rai Rai Ken/Mee Noodle Shop/Momentea/Saranda in earlier batches):
   "Shin West" (registered DOHMH name for "Shinn West") and "Shinn East"
   are sibling Hell's Kitchen/East Village locations of Ume Hospitality
   Group; "Shoo Shoo" (UES) and "Shoo Shoo Nolita" are the same brand's
   two Manhattan locations. Also skipped "Shogun Omakase" on the fork's
   finding of a second Greenwich Village location under the same name,
   and "Shun Lee" as a third sibling of the already-hand-checked "Shun
   Lee Palace" (confirmed via a DB sweep: `%SHUN LEE%` returns both
   rows). By contrast, kept "Shoo Loong Kan" (DOHMH's name for the
   international "Xiaolongkan" hot-pot chain) despite its size, since a
   DB sweep for `%LOONG KAN%`/`%XIAOLONGKAN%` found only this one
   Manhattan row and its other US locations (Queens, NJ, TX, IL, NV) are
   all outside Manhattan -- consistent with the Manhattan-only-scope
   convention (Mastro's Steakhouse, Maxi's Noodle 3, Moonburger). 5
   not-public-restaurant skips: the Sheraton New York Times Square's two
   back-of-house "- Pantries"/"- Pastry Kitchen" DOHMH rows (confirmed
   not public-facing), "Shearman Cafe" and "Shiseido" (both corporate
   employee cafeterias), and "Shubert Theatre" (a Broadway theater-lobby
   concession, not a walk-up public business). The Sheraton's own main
   listing (Hudson Market, genuinely public) was left unpriced for lack
   of a sourced dollar figure rather than excluded outright. 1 ambiguous
   skip: "Shelly's" (99 Allen Street) -- possible identity overlap with
   an unrelated Queens "Shelly's Cafe" and a "Shelly's Trattoria"
   elsewhere, not confidently resolved. 7 more skipped for lack of a
   confirmable price despite being real operating businesses (Sheraton
   main listing, Sherwood To Go, Shibuya, Shmone, Short Stories,
   Shukette, Shy Shy). 23 of the 42 priced, each confirmed via a direct
   DB query (exact name, address, `count(*)=1`, `price_source='unknown'`)
   before being added: Shabu Shabu Mayumon, Shabu Tatsu, Shade, Shades
   of Green, Shaffer's, Shiki Omakase, Shima Sushi, Shin Takumi,
   Shinbashi 72, Shinjuku Ramen, Shinpi Omakase, Shinsen, Shinzo
   Omakase, Shiraz Kitchen, Sho Tse, Shoo Loong Kan, Shosh, Showa Era,
   Shrine / Yatenga, Shrumz Cafe, Shu Jiao Fu Zhou, Shuka, Shuya.
   DB-verified totals after this batch (direct re-run of
   `independent_prices.py`): 1,276 independent businesses (1,551 priced
   spots).
   **Batch 113** covered the "SI-" through "SL-" names right after
   "Shuya" (46 candidates, Sicily Osteria through Slicehaus Pizzeria).
   Caught one genuine duplicate DOHMH registration confirmed both by the
   DB and by outside research: "Silver Palace Chinese Restaurant" and
   "Silver Paplace Chinese Food" share the exact same address (1430
   Saint Nicholas Avenue) and the same phone number/misspelled website
   domain -- the same physical restaurant under two rows, priced once.
   Skipped several real multi-location brands the DB's single Manhattan
   row would otherwise have hidden: Sid Gold's Request Room (also
   Nashville/DC), Sideway Tacos (storefront plus several branded food
   trucks across Manhattan), Sido Falafel & More (ambiguous
   related-brand evidence), Sigiri NY (an Edison, NJ location under the
   same name is still active), Sing NYC (really "Sing Choi Kee," a
   Hong Kong chain with Flushing/West Nyack/Malden locations), Sip &
   Scoop (a separately-run multi-location concept across several US
   states), Skinny Cantina (a second Long Island City location), and
   Slate Cafe / Slate Coffee + Kitchen (same "Blank Slate" brand, three
   Manhattan locations under near-identical names). Also skipped four
   businesses that turned out to read as CLOSED on current review sites
   despite the DB's `status='active'` -- Sidewalk Cafe, Silver Apricot,
   Sip Coffee, Sip Sak -- flagged here for a DB status re-check rather
   than silently dropped; not yet acted on. Kept "Skewr / Brewr / Stone
   & Soil / Rosehill Rooftop," four co-located concepts inside the Park
   South Hotel under one hospitality group, consistent with this
   project's Shrine/Yatenga co-located-sibling precedent. 20 of the 46
   candidates priced, each confirmed via a direct DB query (exact name,
   address, `count(*)=1`, `price_source='unknown'`) before being added:
   Siena Bakehouse / Siena Pizza, Siena Cafe, Silk Road Cafe, Silver
   Palace, Silver Palace Chinese Restaurant, Sin City Burger, Singapore
   Social, Singlish, Sip & Sizzle, Sip + Co, Sir Henrys, Sisters, Sita
   Thai Restaurant, Skewr / Brewr / Stone & Soil / Rosehill Rooftop,
   Skin Contact, Sky55 Bar and Grill, Skylight Diner, Slattery's
   Midtown Pub, Slice Pizza, Slicehaus Pizzeria. DB-verified totals
   after this batch: 1,296 independent businesses (1,571 priced spots;
   2,402 total hand-checked spots including chains).
   **Batch 114** covered "Smacking Burger" through "Sophra Grill" (64
   candidates). Resolved the "Smoke"/"Smoke Jazz & Supper Club" pair as
   a confirmed single physical venue under two DOHMH registrations at
   the identical address (2751 Broadway) -- priced once, under the
   longer name. Skipped eleven real multi-location brands the DB's
   single Manhattan row would otherwise have hidden: Smash House
   (10-11 kosher locations), Smashed Express/Smashed NYC (4+ locations
   plus SF, same brand), Smashy Burger (NYC + Budapest), Smokin' Joe
   (same owner also runs a Singapore location), Smoove Ice Cream (NYC +
   Milpitas CA), Smør/Smør Bakery (4 locations/concepts under the same
   two owners), Soba Noodle Azuma (a second Midtown spot plus an
   affiliated Fort Lee, NJ location), Social Circle at Cambria Hotels
   (the hotel brand's house-restaurant concept used at many Cambria
   properties nationwide), Sogno Toscano (6+ locations, NY/CA/AZ),
   Somewhere Nowhere (a national/international nightlife brand), and
   Somm Time (3+ NYC addresses under the same name). Skipped Somtum Der
   NYC as confirmed closed (May 2026) despite the DB's active status --
   another one for the status-recheck pile alongside batch 113's four.
   Five candidates (Song E' Napule UWS, Song' E Napule, Sonnier &
   Castle, Sonny's Pub, Soogil, Soom Soom) were left unpriced because
   the fork's web-search budget ran out mid-batch before it could
   confirm a number, not for a data-quality reason -- genuine carryovers
   for batch 115, same "not reached" category as several earlier
   batches. One additional carryover held back on principle rather than
   budget: "Song Bo Yuan" had a price but an admittedly incomplete
   multi-location check (the fork ran out of search budget before
   fully ruling out a chain) -- skipped this batch rather than trusting
   a partial check, the same caution applied to Mr. Purple in batch 81
   (then resolved in batch 82). 31 of the 64 priced, each confirmed via
   a direct DB query (exact name, address, `count(*)=1`,
   `price_source='unknown'`) before being added: Smacking Burger, Smile
   Burger, Smiley Coffee, Smithereens, Smithfield Hall, Smoke Jazz &
   Supper Club, So Good, Sobaya, Social 45, Society Billards & Bar,
   Society Cafe, Soda Club, Sofia Pizza Shoppe, Sofia Wine Bar, Sofia's
   of Little Italy, Sofrito, Soho Cigar Bar, Soho Diner, Soho Room,
   Soho Sushi, Soho Thai, Sojourn Social, Soju Haus, Sol Maya
   Restaurant, Soledad, Solid State Coffee, Soma Salads, Sombrero,
   Sonnyboy, Soothr, Sophra Grill. DB-verified totals after this batch:
   1,327 independent businesses (1,602 priced spots; 2,433 total
   hand-checked spots including chains).
   **Batch 115** resolved all 7 batch-114 carryovers plus 72 more
   candidates from "Sopo" through "Stage Star Deli" (stopping before
   the out-of-scope "Starbucks" cluster), pricing 40. Two same-brand
   pairs skipped via real ownership research rather than a DB
   row-count hit: Song' E Napule / Song E' Napule UWS (songenapule.us
   confirms one brand, two Manhattan addresses), Stafili / Stafili Wine
   Cafe (same brand, Tribeca + West Village). Kept two differently-
   addressed "Spiga" restaurants (Upper West Side "Spiga Trattoria" vs.
   Upper East Side "Spiga Ristorante & Cocktail Bar") as unrelated
   businesses despite the identical short name. Also skipped: SourAji /
   SourAji West (same $100-omakase brand, East Village + Chelsea),
   Souvlaki GR (3 Manhattan locations), Spicy Moon (3 Manhattan
   locations), SPiN (2 Manhattan ping-pong-bar locations), Spitfire
   Coffee & Sandwich (same operator as a second "Spitfire Cheese &
   Sundry" spot), Spot Dessert Bar (2+ Manhattan locations),
   Springbone Kitchen (12-location NYC mini-chain), plus a cluster of
   non-qualifying venues (billiards/karaoke/ping-pong lounges with
   bar-snack-only menus, a strip club, private catering and corporate
   cafeterias, a dinner-cruise boat, hotels with no public restaurant,
   a members-only club, theater concessions, a dive bar with no food).
   Southgate Restaurant (JW Marriott Essex House) confirmed closed,
   added to the status-recheck pile. DB-verified totals after this
   batch: 1,367 independent businesses (1,642 priced spots; 2,473
   total hand-checked spots including chains).
   **Batch 116** covered "Star on 18th Diner Cafe" through "Supreme
   Eats Pizza & Pasta" (80 candidates), pricing 47. Caught two real
   hidden-chain cases an `ILIKE` address sweep found but the research
   fork's own per-candidate check missed entirely: "Stout" (60 East
   41st Street) is the same "Stout NYC" brand as three other
   already-known Manhattan addresses (confirmed via WebSearch), and
   "Sullivan Street Bakery" turned out to have 3+ active Manhattan
   locations despite the fork concluding it was the sole flagship --
   both skipped. **New kind of skip reason:** "Stoned Pizza" is a
   legitimate single-Manhattan-location business under this project's
   scope convention, but its only sourced pricing is for a
   cannabis-dosed tasting menu -- excluded on venue-suitability
   grounds for a general-audience student app, not the usual
   pricing/multi-location reasons. A genuine duplicate-address pair,
   "Super Nice Coffee and Bakery" / "Super Nice Pizza" (same 196 West
   108th Street DOHMH address), was handled cautiously: priced the
   former (reliable sourcing), left the latter unpriced after outside
   sources placed a near-identically-named pizza business at a
   different address under the same ownership. DB-verified totals
   after this batch: 1,414 independent businesses (1,689 priced
   spots; 2,520 total hand-checked spots including chains).
   **Batch 117 (partial)** hit this project's recurring shared-session
   WebSearch-budget wall (documented in batches 61-65 and 73) almost
   immediately -- the research fork exhausted the session's 200-call
   allowance after fully researching only 12 of ~95 candidates from
   "Supreme Pizza" through "Szechuan Gourmet" (a batch dominated by a
   long run of individually-named sushi restaurants), confirmed by a
   direct test call afterward. Rather than grind through the remaining
   ~83 candidates with a degraded WebFetch-only fallback (the batch-73
   lesson), this session stopped and priced only the 7 of 12 that were
   solidly sourced: Supreme Pizza ($2.25 slice), Supreme Restaurant
   ($5.95 scallion pancake), Sushi 21 ($7.95 teriyaki roll), Sushi 295
   Mercer ($9.95 California roll), Sushi 35 West ($9.00 scallion
   roll), Sushi 456 ($12.00 spicy tuna piece), Sushi 88 ($9.00 avocado
   roll). Skipped "Sushi & Bento by Mr Lim" (both DB rows, a confirmed
   3+ Manhattan-location food-hall brand) and "Susan's Kitchen
   Catering and Events" (confirmed catering-only). DB-verified totals
   after this batch: 1,421 independent businesses (1,696 priced spots;
   2,527 total hand-checked spots including chains).
   **Left for batch 118 -- needs a genuinely new Claude Code session,
   not just a new fork in this one, per the batch 65/73 precedent:**
   3 not-fully-resolved candidates ("Suram - Serano" -- two co-tenant
   businesses sharing one DOHMH name, needs disentangling; "Surf City
   Pizzeria III" -- confirmed Manhattan-only-scope-eligible but no
   price found yet; "Suross Thai Bistro" -- only a vague price found),
   plus the entire unresearched remainder of the "Sushi Akira" through
   "Szechuan Gourmet" slice (~80 names, including several
   known-brand-pattern candidates flagged for careful multi-location
   checking: Sushi by Bou, Sushi of Gari, Sushi Lab, Sushi Sasabune,
   Sweet Rehab, Sushiro Times Square, Szechuan Gourmet). The
   status-recheck pile is unchanged this batch -- still Sidewalk Cafe,
   Silver Apricot, Sip Coffee, Sip Sak (batch 113), Somtum Der NYC
   (batch 114), Southgate Restaurant (batch 115), Star on 18th Diner
   Cafe (batch 116) -- no code path exists yet to flip a spot's
   `status` to closed. "Star's Cafe (Westin Hotel)" and "Star Pizza"
   were left unpriced on a weaker, separate basis -- an unresolved
   business-identity question, not a confirmed-closed claim -- worth
   a fresh look in a future batch.
   **Batch 118** ran in a genuinely new Claude Code session as
   prescribed, and the WebSearch budget held up for the entire ~85-name
   remainder of the slice with no exhaustion this time. Priced 63 new
   businesses, nearly all individually-named sushi/omakase counters:
   Surf City Pizzeria III, Suross Thai Bistro, and 61 "Sushi"/"S"-named
   spots including several flat-priced omakase formats ($45-$250)
   consistent with the Mori/Studio 151 convention for tasting-menu-only
   businesses. One hidden-chain cluster already suspected from batch
   117 was confirmed and skipped: Sushi of Gari / Sushi of Gari 46 /
   Sushi of Gari, Upper East Side (same restaurant group, multiple
   active Manhattan locations). Also newly skipped on confirmed
   multi-location/closed grounds: Suram - Serano (3-location chain),
   Sushi by Bou (both DB rows, 5+ locations), Sushi Counter Limited
   (3 locations), Sushi King (2+ locations plus a separate unrelated
   same-named business), Sushi Lab - East Village (confirmed closed
   July 2026), Sushi on Jones (DB address itself shows a Yelp "CLOSED"
   tag, too risky to price), Sushi Tokoro (2 active addresses), Suteishi
   (2 active addresses), Swagat (2 active locations), Sweet Rehab /
   Sweet Rehab Pastry Shop (2 active addresses, same brand), Szechuan
   Gourmet (2 active locations). "Sweetie" was skipped for lack of an
   itemized menu price (cocktail bar). Two candidates were excluded on
   address mismatches too large to trust despite the fork reporting a
   price: "Sushi Tokyo NYC" (fork sourced 121 W 19th St, a Chelsea
   address; our DB row for this name is 660 Amsterdam Avenue, Upper
   West Side -- a different neighborhood entirely, almost certainly a
   different business under a coincidentally identical name) and
   "Sushi Makoto" (fork sourced 208 West 14th Street; our DB row is 204
   West 14th Street -- a small but unexplained number mismatch on the
   same block, excluded out of caution per the Mira/Morgan Cafe
   precedent rather than assumed close enough). One spelling mismatch
   was resolved in the other direction and kept: "Sushi Katsui" (DOHMH
   spelling) shares its exact DB address (357 6th Avenue) with the
   "Sushi Katsuei" name used by every outside source, confirming the
   same business despite the differently-spelled registration -- priced
   using its $130 signature omakase. DB-verified totals after this
   batch: 1,483 independent businesses (1,758 priced spots; 2,589 total
   hand-checked spots including chains).
   **Batch 119** covered the DB slice right after "Szechuan Gourmet,"
   "T & J Jamaican Flava" through "TAQ," stopping there on the same
   shared-session WebSearch-budget wall (200/200) documented since
   batch 61 -- this time hit partway through a single continuous batch
   rather than at the start. Priced 48 of the researched candidates.
   Excluded two on address mismatches caught during the DB cross-check:
   "Tacos 1986 / Mixteca" (fork sourced 1 Cornelia Street; our DB row
   is 162 West 4th Street, a different address entirely) and "Tallow
   Steakhouse" (fork sourced 436 5th Avenue; our DB row is 424 5th
   Avenue, a 12-number gap too large to trust, unlike the smaller
   Moc Mac/Tabu-style gaps accepted elsewhere). Skipped several
   confirmed multi-location/closed businesses: T-Swirl Crepe (3+
   locations), Tacombi at Fonda Nolita (7+ "Tacombi" group locations),
   Taco Tek Mexican Grill (2 locations), Tacos Del Barrio (2
   locations), Tacos Time Square (2 addresses), Tacovision (closed),
   Tada (Yelp "CLOSED" tag), Tadhana (closed, relocating), Takahachi /
   Takahachi Tribeca (2-location sushi group -- note "Takahachi Bakery"
   is a separate single-Manhattan-location business under the same
   broader brand and was priced), Tal Bagel (5 addresses), Tal Korean
   Bistro (closed indefinitely), Talea Beer / Talea Beer Co. (same
   brewery, 4+ locations), Talkin' Tacos (2 locations), Tamarind
   Tribeca (same ownership as Tamarind Flatiron, both active), Tanoshi
   Sushi Sake Bar / Tanoshi Tei (same ownership, adjacent addresses),
   Tao Downtown/Tao Nightclub / Tao Uptown (TAO Group, 2 locations).
   Also skipped for non-qualifying reasons: Taboga (no itemized food
   menu), Taiwanese Yummy (no fixed address, appears to be a pop-up
   vendor), Tao Sushi/Fratelli (in-arena MSG concession, ticket-only),
   Tap Room Grab & Go (inside the private New York Athletic Club),
   Tap-A-Keg (dive bar, no priced food), Tapas on Lex (no confirmable
   public menu). "Tamashii Ramen" was left unresolved -- every location
   the fork found online is in Queens, but our DB row's address (2905
   Broadway) is genuinely a Manhattan address (Morningside Heights,
   near Columbia) -- the fork's web research may simply have missed a
   real Manhattan location rather than this being a wrong-address
   case; worth a dedicated re-search in a future batch rather than
   guessing either way. DB-verified totals after
   this batch: 1,531 independent businesses (1,806 priced spots; 2,637
   total hand-checked spots including chains).
   **Batch 120** finished the 16-candidate remainder left over from
   batch 119 (Taqueria 86 through Tartine) and closed out the "Tamashii
   Ramen" carryover question. Priced 12: Taqueria 86 ($9.95), Taqueria
   By El Prieto NYC ($7.07), Taqueria Condesa ($5.00), Taqueria
   Guadalupe ($7.50), Taqueria San Pedro ($5.25), Taqueria Santa Fe
   ($7.00), Taqueria Sol Maya ($4.75), Taqueria Y Paleteria ($4.75),
   Tara Kitchen ($9.00), Tara Rose ($11.00), Tartina ($8.00), and
   Tartine ($10.00). Two of these were Manhattan-only-scope calls
   consistent with Mastro's/Maxi's Noodle 3: Taqueria By El Prieto NYC
   (2 San Diego-area locations, 1 Manhattan) and Taqueria Santa Fe (a
   real 3-borough chain -- Sunnyside Queens, Bushwick Brooklyn, this
   East Harlem spot -- but only one active Manhattan location). Skipped
   four on confirmed real multi-Manhattan-location grounds the fork's
   explicit per-candidate check caught: Taqueria Diana (2 active
   Manhattan addresses, Hell's Kitchen + East Village), Taqueria El
   Chato (2 active Manhattan presences, West Village + a Time Out
   Market Union Square stall), and a same-ownership-group pair,
   Taqueria Gramercy / Taqueria St. Marks Pl (both active Manhattan
   locations of one brand). "Tamashii Ramen" was resolved and
   excluded outright, not just left unpriced: its DOHMH address
   "2905 Broadway" turned out to be a borough-tagging artifact of the
   real address "29-05 Broadway, Astoria, Queens" -- an actual Queens
   business mistagged as Manhattan in this seed data, not a real
   Manhattan location the earlier batch's web research had simply
   missed. DB-verified totals after this batch: 1,543 independent
   businesses (1,818 priced spots; 2,649 total hand-checked spots
   including chains).
   **Batch 121** covered "Tasca" through "The Campbell" (150
   candidates, 11 pre-filtered as already `count(*) > 1`), pricing 90
   of the remaining 139. Several Manhattan-only-scope calls: Tea Leaf
   & Creamery (GA/AZ/FL locations, 1 Manhattan), Teppanyaki One
   (Brooklyn sibling, 1 Manhattan), Teriyaki Madness (national chain,
   confirmed 1 Manhattan location), TFS Burger Works (NJ + a planned
   Brooklyn location, 1 Manhattan). Kept two borderline-venue
   judgment calls: The Cafe @ Cornell Tech (Roosevelt Island campus
   cafe confirmed open to the general public, unlike the Ritz-Carlton/
   Shearman/Shiseido cafeteria skips in earlier batches) and The Bronx
   Brewery (a Hudson Yards mall taproom/concession, genuinely public).
   Two price-variance flags kept with the lower/restaurant-sourced
   figure: The Bar Room ($19 own listing vs. $19-28.50 on delivery
   platforms), The Bread Factory Cafe ($12.95 mid-range vs. $7.79-
   $16.84 across sources). 12 skipped on confirmed real
   multi-Manhattan-location grounds: Tasti D-Lite, Tasty Picks #3,
   Ten Thousand/Ten Thousand Coffee (3 Manhattan locations), Terravita/
   Terravita Bar & Kitchen (same group), Texas Chicken/Texas Chicken &
   Burgers/Texas Fried Chicken (same "Tex's Chicken & Burgers" brand,
   7 locations), Texas Rotisserie, The Ainsworth Midtown, The Bistro
   (Courtyard)/The Bistro at the Courtyard & Residence Inn (same
   generic Marriott house-restaurant concept, two properties), The
   Boil, The Butcher's Daughter. Also skipped: Teamakers (ambiguous
   chain affiliation), Thai Market (confirmed closed, Dec. 2025 fire --
   added to the status-recheck pile), Tastings (rebrand/ambiguous
   current name), TB Common and The Cafe At Bob (couldn't confirm
   either business currently exists at its DOHMH address), five
   not-a-public-restaurant skips (Taste NY Bistro, Temple Court Events
   Kitchen, The Big Apple, The Bowery Ballroom, The Box), five
   no-food-menu/drinks-only skips (Tawny, Temple Bar, The Auction
   House, The Back Room, The Bitter End, The Boiler Room), one
   private-club skip (The Brook), one ambiguous-pop-up skip (The Boiis
   Co), one ferry-access/seasonal skip (The Art Center Cafe, Governors
   Island), and one relocated/ambiguous-status skip (The Cafe At
   Fotografiska). **Five estimated/unconfirmed prices rejected rather
   than used, per the standing no-fabrication rule (same bar as Mt.
   Shootao Hot Pot/Blue Ribbon Fried Chicken):** Tatte Bakery & Cafe,
   Ten Ren's Tea Time, Terrace Café, Terremoto Coffee, The Blue
   Lobster -- each had only a vague range or unconfirmed estimate, no
   actual sourced single-item price. Terminal 5 and The Boardroom were
   in the dispatched candidate list but the fork's report never
   addressed either -- left as carryovers, not a data-quality skip.
   Also surfaced (not acted on, outside this batch's alphabetical
   range): two pre-existing duplicate dict keys, "Sushi Nakazawa" and
   "Sylvia's," each appearing twice in `independent_prices.py` --
   worth a cleanup pass in a future batch. DB-verified totals after
   this batch: 1,637 independent businesses (1,912 priced spots;
   2,743 total hand-checked spots including chains).
   **Batch 122** resolved the two batch-121 carryovers (Terminal 5 --
   confirmed no-food concert venue, skipped; The Boardroom -- priced
   $33.00) plus the next 26 names ("The Canuck" through "The Corner
   Chinese Restaurant," 9 more pre-filtered as already `count(*) > 1`:
   The Capital Grille, The Consulate, The Copper Still, The Famous
   Jimbo's Hamburger Palace, The Flatiron Room, The Grey Dog, The Gyro
   Project, The Hummus & Pita Co., The Kati Roll Company). Pricing 16
   of 28 researched before this session's shared WebSearch budget hit
   its 200/200 cap again (the same recurring wall since batches
   61-65/73/117), confirmed exhausted with a direct one-query test
   before writing this up. Three estimated/unconfirmed prices rejected
   per the no-fabrication rule: The Celtic Rail NYC, The Churchill
   Tavern (vague price ranges, no exact confirmed item), The Coffee
   Haus (one combo component itself an estimate). One double-counting
   catch: The Cloud Hotel is the hotel itself, not a separate
   restaurant from its own "The Cloud One Deli" (priced separately).
   Six not-a-public-restaurant/no-food skips: The Carnegie Cigar Club
   and Lounge, The Century Association, The Club, The Club @ 9 West,
   The Cock, The Cornell Center of New York (likely "The Cornell
   Club," membership-restricted), The Corner (JPMorgan HQ employee
   amenity). Two ambiguous-sourcing skips: The Clock, The Concord /
   Sistem. One multi-location skip: The Capital Grille #8074 (same
   chain, store-number suffix). DB-verified totals after this batch:
   1,653 independent businesses (1,928 priced spots; 2,759 total
   hand-checked spots including chains).
   **Batch 123** ran in a genuinely new Claude Code session (per the
   batch 65/73/117/122 precedent) and covered "The Corner Deli / La
   Esquina Cantina" through "The Famous Cozy Soup 'N Burger" (35
   candidates, 2 more pre-filtered as already `count(*) > 1`: The
   Famous Jimbo's Hamburger Palace, The Flatiron Room). Priced 19 of
   35. The research fork's first run returned instantly with zero
   tool calls (the same "echoed the brief back without doing the
   work" failure mode first seen in batch 118) -- caught immediately
   and resent before it did any real research. Two skips went beyond
   what the fork itself flagged: The Expat (fork-sourced address, 64
   Tiemann Place, doesn't match the DB row's 195 Claremont Avenue --
   same neighborhood, different street, Mira/Morgan Cafe-style
   caution) and The Famous Cozy Soup 'N Burger (inconsistent sourced
   price range plus a contradictory open/closed signal across
   sources). The Donut Pub (the "THE" variant) was confirmed the same
   2-location brand as the already-excluded "Donut Pub" from batch
   69. The Corner Deli / La Esquina Cantina was confirmed a
   differently-named row of the 4-location "La Esquina" chain; The
   Dawson a sibling of "Dawson 39." The Crooked Knife, The East Pole
   (3-location group), and The Elk / The Elk on Mott (2-location,
   same owner) were each confirmed real multi-location chains despite
   independently reading `count(*) = 1`. Three private-club/non-public
   skips: The Cosmopolitan Club, The Faculty Club (Columbia
   University), The Faculty House (Columbia University). Two
   no-confirmable-price skips (vague ranges only): The Dancer, The
   Eighth. Two no-food/no-sourceable-menu skips: The Duplex
   (drinks-only), The Delancey (third-party vendor, no public
   pricing). A first draft of the dict insertion silently dropped "The
   Dakota Bar" -- caught by cross-checking the seed script's matched-
   name list against all 19 intended names before committing. DB-
   verified totals after this batch: 1,672 independent businesses
   (1,947 priced spots; 2,778 total hand-checked spots including
   chains).
   **Batch 124** covered "The Fancy Kook" through "The Half Pint /
   Ernie's Bar" (41 candidates, 4 more pre-filtered as already
   `count(*) > 1`: The Famous Jimbo's Hamburger Palace, The Flatiron
   Room, The Grey Dog, The Gyro Project). Priced 27 of 41, zero
   address mismatches among the priced set. One hidden-chain pair
   confirmed via ownership research: The Grisly Pear / The Grisly
   Pear Midtown (same comedy-club group, 2 active Manhattan
   locations) -- both skipped. One address mismatch caught by the
   fork's own research: The Fulton (sourced as Jean-Georges' "The
   Fulton by Jean-Georges" at 89 South Street, but the DB row is 95
   South Street, a different business a few doors down). Skips:
   The Guthrie Inn (drinks-only), The Friends Experience (ticketed
   attraction), The Georgian Suite Kitchen (private residents-only
   dining), The Great Cabin (contradictory open/closed status across
   sources, same bar as batch 123's Famous Cozy Soup 'N Burger), and
   six no-confirmable-price skips (The Fancy Kook, The Fitch Coffee
   Bar, The Fountain Bookshop, The Foyer at New York Vintners, The
   Francis Kite Club, The Gaf West, The Garrett). DB-verified totals
   after this batch: 1,699 independent businesses (1,974 priced
   spots; 2,805 total hand-checked spots including chains).
   **Batch 125** covered "The Hamilton" through "The Langham" (43
   candidates, 2 more pre-filtered as already `count(*) > 1`: The
   Hummus & Pita Co., The Kati Roll Company). Priced 25 of 43 before
   the shared WebSearch budget ran out again (same recurring wall as
   batches 61-65/73/117/119/122). The fork also silently dropped "The
   Hamilton" from its report entirely -- not priced, not skipped, not
   flagged as a carryover, just absent -- caught by counting names
   against the original list, the same omission pattern as Terminal
   5/The Boardroom in batch 121. One real hidden-chain pair confirmed
   via ownership research despite each independently reading
   `count(*) = 1`: The Handfulled Noodle / The Handpulled Noodle (same
   3-location chain under two DOHMH spellings). One duplicate-
   registration skip: The Immigrant Tap Room (same business/address
   as the priced The Immigrant Wine Bar). One same-corner-building
   address call, kept: The Hawksmoor (109 E 22nd St sourced vs. 287
   Park Ave South in the DB -- same corner). One address-mismatch
   skip: The Irish Exit (sourced address on a different street
   entirely). Two left genuinely unresolved rather than guessed: The
   Hub (DB address doesn't match the only source found) and The
   Jaguar (plausible address match among several candidates, but no
   price sourced for any of them). DB-verified totals after this
   batch: 1,724 independent businesses (1,999 priced spots; 2,830
   total hand-checked spots including chains).
   **Batch 126 resolved every batch-125 carryover and the full fresh
   slice in one pass** -- all 6 carryovers (The Hamilton, The Kunjip,
   The Land of Beer, The Landing, The Landmark Tavern, The Langham)
   plus "The Last Resort" through "The Mayfly" (39 more candidates, 2
   pre-filtered as already `count(*) > 1`: The Little Beet, The Malt
   House). This session's shared WebSearch budget held up for the
   whole run -- no exhaustion wall this time. Priced 27 of the 45
   researched. One address-mismatch catch beyond the fork's own
   flagging: The Lobster Club (fork-sourced 98 E 53rd Street per Major
   Food Group's own site vs. the DB row's 99 E 52nd Street, a
   different block) -- excluded, same Mira/Morgan Cafe/Fulton caution,
   despite the fork reporting it as cleanly priced with no concern.
   Two hotel-restaurant naming calls consistent with existing
   convention: The Lowell priced from its in-house restaurant
   Majorelle's menu (same address, different DOHMH-registered name,
   same pattern as The Mark Restaurant/The Mark Hotel), and newly The
   Manner from its in-house restaurant The Otter. Three "ambiguous
   name" skips the fork reported were instead resolved by matching the
   DB row's address to one of the fork's own candidates: The Library
   (confirmed drinks-only once disambiguated -- still skipped, now for
   a confirmed reason), The Mansion (priced, $3.50 toast, matched to
   the 1945 diner not the unrelated Italian restaurant), The Lions
   (priced, $12.00 mortadella sandwich, matched to The Lions Bar &
   Grill). Two more ambiguous names chased down to genuine skips: The
   Living Room (Faena Hotel restaurant, but only a bundled tasting-menu
   price found, no single-item price -- no-estimate rule), The Maze
   (confirmed a members-only alcohol-free club, not public dining).
   DB-verified totals after this batch: 1,751 independent businesses
   (2,026 priced spots; 2,857 total hand-checked spots including
   chains).
   **Batch 127 covered "The Mean Fiddler" through "The Owl's Tail"**
   (38 candidates, 2 pre-filtered as already `count(*) > 1`: The
   Mermaid Inn, The Oasis Cafe). Priced 18 of 38. Two hidden-chain
   risks flagged in advance were both confirmed correct by the fork's
   own research: The Mountain House (23 Saint Marks Place) is the same
   address as the already-excluded "Szechuan Mountain House" chain
   under a truncated DOHMH name; The Noodle (370 Malcolm X Boulevard)
   is the same address as "The Handpulled Noodle | Central Harlem,"
   the chain already excluded in batch 125 -- both skipped. One real
   multi-location catch the fork made unprompted: The Migrant Kitchen
   (3 active NYC locations) despite reading `count(*) = 1` here. One
   add-on item overridden against the fork's own pricing: The Milling
   Room's $6.00 bread-service starter was excluded as not a full dish,
   same convention that already sank a potato side (The Leopard at des
   Artistes) and individual cheese pieces (The Lavaux). One address
   nuance kept rather than treated as a mismatch: The Modern's
   commonly-cited "9 West 53rd Street" is one door from the DOHMH row's
   "11 West 53rd Street," same MoMA-adjacent building, same
   close-enough call as Moc Mac (batch 78). Two Met Museum cafes were
   skipped on the same ticketed-admission basis as other ticketed
   attractions, even though one had a sourceable price -- a judgment
   call worth revisiting if museum cafes should be treated
   differently. DB-verified totals after this batch: 1,768 independent
   businesses (2,043 priced spots; 2,874 total hand-checked spots
   including chains).
   **Batch 128 covered "The Palace" through "The Restaurant at
   Gilder"** (38 candidates, 4 pre-filtered as already `count(*) > 1`
   or an obvious chain franchise: The Pastry Box, The Perfect Pint,
   The Smith, a Dunkin' Donuts franchise under a combo DOHMH name).
   Priced 24 of 38. A suspicious "2"-suffix name pair (The Pho / The
   Pho 2) was chased down rather than guessed either way -- press
   coverage named The Pho 2's owner as unrelated to The Pho
   Lexington's, and the near-identical menu pricing turned out to be
   standard Vietnamese-menu convention, not a hidden-chain signal --
   both kept. A same-address pair (The Parlour Room / The Ragtrader /
   Bo Peep, both at 70 West 36th Street) was confirmed via press
   coverage as genuine "sister establishments" sharing a building at
   different units with different concepts, the same floor-cluster
   pattern as Miss Korea/Jin/Sun from an earlier batch -- both priced
   rather than one skipped as a duplicate. The Pony Bar's Hell's
   Kitchen sibling is confirmed closed (Yelp "CLOSED" tag) -- same
   closed-sibling convention as Max Brenner/Moonlight -- kept. One
   real hidden-chain catch: The Parisian Tea Room has a second
   location in Morganville, NJ sharing the same phone number and
   website -- skipped. DB-verified totals after this batch: 1,791
   independent businesses (2,066 priced spots; 2,897 total
   hand-checked spots including chains).
   **Batch 129 covered "The Ribbon" through "The Skylark"** (39
   candidates, 1 pre-filtered as already `count(*) > 1`: The Smith).
   The research fork hit the shared-session WebSearch-budget wall
   after 23 of 39 names, pricing 14. A second fork dispatched to test
   whether the budget had recovered within the same session (per the
   batch 74 precedent) found it still exhausted immediately -- this
   constraint is not always within-session recoverable. One address
   nuance worth noting: "The Rutherord" is the DOHMH data's own typo
   for "The Rutherford" -- matched verbatim in the dict since the
   seed script requires an exact string match. Two corner-building
   calls kept (The Roxy Hotel/The Django, The Sea Fire Grill, The
   Skylark), same convention as The Hawksmoor/Moc Mac. **One
   self-caught omission, not a fork's this time:** my own first dict
   edit silently dropped "The Rose" due to a copy-paste error (a
   stray duplicated comment, no key) -- caught by cross-checking the
   seed script's matched-name list against the batch's intended names
   before writing this up, same discipline previously applied only to
   fork output. DB-verified totals after this batch: 1,804 independent
   businesses (2,079 priced spots; 2,910 total hand-checked spots
   including chains).
   **Batch 130 resolved all 17 batch-129 carryovers** (The Soiree
   through The Stumble Inn) in a fresh session, per that same
   precedent -- the fresh session's WebSearch budget held for the
   whole 17. Priced 12 of 17. One dispatch mishap caught before it
   could cause harm: the first research fork returned instantly with
   zero tool calls (silently did no work, no error) -- caught by
   checking its usage stats before trusting its absent findings; a
   second fork actually did the research. One encoding false alarm
   resolved by checking actual codepoints rather than trusting a
   terminal's mangled display: "THE STATION CAFÉ" looked
   corrupted in a plain terminal but is a correctly-encoded "É" --
   the dict key is the clean name, not a mangled one. One combo
   DOHMH registration priced with a genuine tie (The Spotted Dog /
   Culture in a Bowl, two concepts at one address). The "two different
   Standard Hotel properties" risk flagged in batch 129 resolved
   cleanly -- both are separate DB rows, both priced (The Standard
   Biergarten/Grill/Soda Shop at the High Line property, The Standard
   East Village at the separate East Village property). Five skips:
   The Spa Club (guest-only spa cafeteria), The Spring Lounge
   (drinks-only), The Square/ Club 5X (private members' club), The
   Stayton Room and The Stonewall Inn (both no-exact-price). DB-
   verified totals after this batch: 1,816 independent businesses
   (2,091 priced spots; 2,922 total hand-checked spots including
   chains).
   **Batch 131 covered "The Summit" through "The Warren"** (39
   candidates, 1 pre-filtered as already `count(*) = 3`: The
   University Club of the City of New York). Priced 25 of 38. WebSearch
   budget held for the whole batch. Two risk flags resolved in the
   priced businesses' favor: The Tuck Room / iPic Theaters is a
   standalone restaurant, not ticket-gated despite iPic being a
   ticketed-cinema chain; The View (10/1 Battery Place, same
   close-enough convention as Moc Mac) is confirmed unrelated to the
   similarly-named Times Square Marriott Marquis revolving restaurant.
   One downgrade from the fork's own "priced" verdict: The Up & Up's
   sourced figure was a price-range floor, not a named item, so moved
   to skipped per the standing no-fabrication rule. **One
   address/identity mismatch worth a separate data-integrity look, not
   just a pricing skip:** The Tiny Cupboard Comedy Club's DB row
   geocodes to Inwood, Manhattan, but the only real business under
   that name is confirmed in Bushwick, Brooklyn -- should likely have
   been caught by the 2026-11-04 Manhattan-only pivot; skipped rather
   than priced, flagged here for whoever next audits borough/geocoding
   data. One sub-venue catch: The Tap Room is the University Club's
   own bar at the same address, skipped on the same basis as that
   already-pre-filtered club. Ten more skips: The Terrace, The Terrace
   / Paradise Club / Lobby Bar, The Tipsy Baker, The Tool Box, The Trie
   Cafe, The Uncommons, The Union Club of the City of New York, The
   Union League Club, The View at Centerview Partners, The Village
   Tavern. DB-verified totals after this batch: 1,841 independent
   businesses (2,116 priced spots; 2,947 total hand-checked spots
   including chains).
   **Batch 132 covered "The Wayland" through "Tiki Chick"** (50
   candidates, 1 pre-filtered as already `count(*) > 1`: Tiger Sugar).
   Priced 31 of 49. WebSearch budget held for the whole batch. Caught
   and corrected four drink-only verdicts the research fork reported
   as "priced" that violated this project's long-standing
   drinks-only-bar skip rule (first established at MacDougal Street
   Alehouse, batch 73): Theory Lounge (Aperol Spritz), Tile Bar
   (Miller Lite), Time Again (house wine), and Timeout Bar & Coffee (a
   pint of lager) were all downgraded from priced to skipped since
   none had a sourced *food* item, only a drink -- moved from this
   batch's 35-priced tally to 31. Confirmed a real 3-location hidden
   chain via the fork's own research: ThisBowl / ThisBowl NoHo /
   ThisBowl NoMad (4 Manhattan locations total) -- all three skipped.
   Also skipped Thompson New York Hotel's "Burger Joint" despite
   confirming it's genuinely public walk-in dining (a famous
   speakeasy-style counter, not a guest-only amenity) -- it still has
   2 other active Manhattan locations (Central Park location, Moynihan
   Food Hall), a real chain regardless of the public-access question.
   Three Guys was kept despite a flagged second "3 Guys on 96th"
   location, since that sibling is confirmed closed on Yelp -- only
   one active location remains, same closed-sibling convention as Max
   Brenner/Moonlight/The Pony Bar. One odd-looking price verified
   rather than assumed wrong: Tikal Mayan's Chiles Rellenos de Pollo is
   $14.56 on the restaurant's own site vs. $21.25 on DoorDash (delivery
   markup) -- used the lower own-site figure per this project's
   own-site-over-delivery-markup convention. One suspiciously-low price
   also verified rather than assumed wrong: Tiki Chick's $5.00 fried
   chicken sandwich was confirmed directly on the restaurant's own
   Toast ordering page -- all of its sandwiches are flat-priced at
   $5.00, not a fabrication. Two hotel-restaurant public-access calls
   resolved in the priced businesses' favor (genuinely public,
   OpenTable-bookable, not guest-only amenities): The Westin Hotel's
   "THE LCL: Bar & Kitchen" and The Whitby Hotel's restaurant/bar.
   Eight more skips: The Westbury (no sourced item price), The Yale
   Club (private members' club), Theater (Fly) (MSG venue concession,
   not standalone), Thierry Atlan (confirmed closed), Third North Cafe
   (NYU dining hall, not public), Thread Lobby Bar (no sourced item
   price, only vague cocktail-price mentions), Three Corners Cafe
   (confirmed closed/replaced), Three Roosters (2nd Chinatown location
   confirmed, real chain), Tick Tock Diner/Butcher and the Banker
   (confirmed 2-location chain with a Clifton, NJ original, close
   metro-area lineage disqualifies the usual outside-NYC-area
   exception), and Tiffany and Co. (Employee Cafeteria) (self-evidently
   not public, skipped without spending search budget). DB-verified
   totals after this batch: 1,872 independent businesses (2,147 priced
   spots; 2,978 total hand-checked spots including chains).
   **Batch 133 covered "Times Deli & Cafe" through "Tomino - Taberna
   Gallega"** (60 candidates, 4 pre-filtered as already `count(*) > 1`:
   Tipsy Shanghai, Toasties, Toby's Estate, Toloache; 3 more already
   researched and skipped in batch 132 as drinks-only bars: Tile Bar,
   Time Again, Timeout Bar & Coffee). Priced 32 of 53 remaining.
   WebSearch budget held for the whole batch. Caught a fabricated-
   looking price before committing: the fork reported Toast's beef
   burger at an oddly precise $20.33, but the restaurant's own Toast
   ordering page shows $19.00 for that exact item (the $20.33 figure
   traced to a delivery-platform markup) -- corrected to the real
   own-site price, same own-site-over-delivery-markup convention as
   Tikal Mayan (batch 132). One candidate downgraded from the fork's
   "priced" verdict after my own follow-up research couldn't pin down
   a reliable price: Tina Lounge -- the fork treated it as the same
   business as "El Tina Fish Market"/"Euros El Tina Restaurant Lounge"
   at the same address (a real same-address identity match, confirmed
   across multiple listings), but the specific $18 "fried fish combo"
   figure didn't match any sourced price found on a follow-up check
   (individual fried fish $15, a 2pc-whiting item $11, a combo platter
   $37-38.60) -- no single reliable number, skipped rather than guessed.
   Two identity/address questions resolved in the priced businesses'
   favor on my own follow-up research: Tio Luca is confirmed the same
   business as "Tio's Bistro" at the identical address (just a
   rebrand/signage change over time, not a different business); Tiny
   Dancer Coffee Shop's DOHMH address (1627 Broadway) is the same
   Broadway/50th Street corner as its commonly-cited subway-concourse
   address (210 West 50th Street) -- same close-enough convention as
   Moc Mac/The Modern. One real hidden-chain cluster confirmed via the
   fork's own ownership research, exactly as flagged going in: Tina's /
   Tina's Cuban Cuisine / Tina's Cuban Cuisine Restaurant are 3 of 4
   Manhattan locations of the same restaurant group -- all skipped.
   Also confirmed via ownership research: Tokuyama Cafe /
   Tokuyamatcha & Onigirazu Bar / Tokuyamatcha & Onigirazu Bar NYC (3
   Manhattan locations, same "Tokuyama Salon" ownership) -- all
   skipped. Toasties / Humbowl and Toby's Estate Coffee were confirmed
   as further locations of the already-excluded Toasties/Toby's Estate
   chains, and Tipsy Scoop was confirmed a national/international
   chain well beyond Manhattan-only scope. Toastique was kept despite
   being a 65+-location national franchise, since this is its only
   Manhattan location (opened 2025) -- Manhattan-only-scope convention.
   Nine more skips: Times Square Cafe and Times Square Market (both
   unconfirmable as standalone single-menu businesses at a shared hotel
   address -- Times Square Market reads as a multi-vendor food-hall
   listing, not one restaurant), Times Square Tower Cafe
   (tenant-exclusive office-tower cafe, not public), Tinos and Tinto
   (real restaurants with no sourceable named-item price), Tiro a Segno
   of New York (confirmed private Italian-American social club), Tito
   Murphy's (confirmed closed), TNT Fried Chicken (no menu posted
   anywhere), Toad Hall (only stale/unreliable archived pricing found,
   current site has no menu), Todd Haimes Theatre (a Broadway theater
   lobby concession, not standalone), and Tom & Jerry's (real menu
   categories found but no specific item price). DB-verified totals
   after this batch: 1,904 independent businesses (2,179 priced spots;
   3,010 total hand-checked spots including chains).
   **Left for batch 134:** no carryovers -- derive a fresh slice from
   the DB row right after "Tomino - Taberna Gallega."
   **Batch 134 covered "Tomiz Cafe" through "Trufa Cafe"** (62
   candidates, 7 pre-filtered as already `count(*) > 1`: Tompkins
   Square Bagels, Tony's Di Napoli, Top Thai, Toraji, Tous Les Jours,
   Traditas Pizza, Triona's). Priced 43 of 62. First research-fork
   dispatch returned only a restated task summary with no real
   research (caught before trusting it, not committed); a retry
   stalled and failed outright after 600s; a second retry completed
   for real. Caught a candidate the fork priced on an unverifiable
   number: Tonchinette's reported $17.00 "classic ramen bowl" traced
   only to an inference from its parent chain Tonchin's own $21-24
   prices, not any real listing for Tonchinette itself -- removed,
   same caution as Tina Lounge (batch 133). One price corrected to the
   restaurant's own-site figure over a higher delivery-platform
   number: Toro Loco's Quesadilla is $15.00 on its own Toast ordering
   page vs. up to $17.60 on third-party delivery -- same
   own-site-over-delivery-markup convention as Toast (batch 133). One
   suspiciously-low price verified rather than assumed wrong: Tropical
   Grill's $2.50 "1/4 Chicken Plain" is corroborated by the same
   menu's $6.00 rice-and-beans combo of the same item. Four real
   hidden-chain/cluster skips confirmed via the fork's own ownership
   research: Tradicionale/Tradisyon (same ownership, AJC Hospitality),
   Tri Dim Shanghai/Tri Dim West (sister restaurants, 2 Manhattan
   locations), Trufa Cafe (sister restaurant to Trufa Pizzeria, 2
   Manhattan locations), Top One Noodle (2 Manhattan locations, same
   phone number). Two chain confirmations kept per the
   Manhattan-only-scope convention: Tonchin New York (LA/Brooklyn
   chain, only 1 Manhattan address) and Trattoria Zero Otto Nove II
   (Bronx/Armonk/Tuckahoe chain, only 1 Manhattan address); Tornado
   Crepes similarly kept (other locations are Brooklyn/Queens only).
   Thirteen more skips: Tomiz Cafe (drink-only pricing), Tongkatsu
   (confirmed closed), Top Hops Beer Shop (no priced item found), Top
   Secret Comedy Club (no kitchen), Toparepa (confirmed closed),
   Treasure Club (confirmed a cocktail bar/lounge, no food menu),
   Triad Theater (not currently serving food), Tribeca Rooftop
   (private event-rental venue), Trinity Public House (drinks-only,
   no food menu), Troop Wings (no business listing found), Tropilyz
   (confirmed multiple active Manhattan locations), Trouble's Trust
   (confirmed closed). DB-verified totals after this batch: 1,947
   independent businesses (2,222 priced spots; 3,053 total
   hand-checked spots including chains).
   **Left for batch 135:** no carryovers -- derive a fresh slice from
   the DB row right after "Trufa Cafe."
   **Batch 135 covered "Trump Bar" through "Tziki"** (58 candidates, 5
   pre-filtered: Trufa Pizzeria as the already-known batch-134 sibling
   chain, plus 4 more already `count(*) > 1`: Twentyonegrains, Two
   Boots Pizza, Two Hands, Two Perrys). Priced 39 of 58. The
   background-agent dispatch path failed twice this session (one
   returned only a restated summary, a retry stalled after 600s), so
   the research for this batch ran directly in the main session
   instead. Two near-identical-name pairs were checked for shared
   ownership on request and cleared rather than skipped: Tu
   Cachapa/Tu Cachapa y Mas (separately incorporated, different
   websites) and Tulcingo Azteca/Tulcingo del Valle (no shared
   ownership found; "Tulcingo" is a common unrelated Mexican
   town-name brand) -- all four priced independently. One real
   hidden-chain cluster confirmed via ownership research: Turntable
   Chicken & Rock, Turntable Chicken Jazz, and Turntable LP Bar &
   Karaoke are all owned by the same person (Kiyoung Lee) -- all three
   skipped. Two more chains caught despite a lone `count(*) = 1` DB
   row each: Tsumo/Tsumo Omakase (same brand, UWS + Kips Bay) and Two
   Hands Tribeca (a confirmed 2nd Manhattan location of the
   already-excluded Two Hands chain); Two Boots West Village similarly
   confirmed as a 3rd Manhattan Two Boots location. One chain kept per
   the Manhattan-only-scope convention: Tsurutontan Udon Noodle
   Brasserie's only other Manhattan location (Union Square) is
   confirmed closed, leaving one active address. Fourteen more skips:
   Trump Bar (no distinct food item beyond drinks), TSQ Food Court
   (confirmed multi-vendor food court), Tu Sonrisa (no fixed menu),
   Tudor City Marketplace (no sourced item price), Tuti Lounge & Bar /
   One One Four / Balcon Rooftop (no confirmable item price, ambiguous
   access), Twenty-Sevens (only a one-day special found), Twisted Knot
   Cafe & Lounge (no confirmable item price), Two Doors Down (confirmed
   drinks-only bar), Two Sisters (no confirmable business/price match),
   Two Tablespoons (confirmed closed), Ty's (confirmed drinks-only
   bar), Typhoon Cafe (drinks-only, no food item). DB-verified totals
   after this batch: 1,986 independent businesses (2,261 priced
   spots; 3,092 total hand-checked spots including chains).
   **Left for batch 136:** no carryovers -- derive a fresh slice from
   the DB row right after "Tziki."
   **Batch 136 covered "Uber" through "Unlisted Rooftop Bar"** (27 of a
   50-candidate slice actually researched before a WebSearch-budget
   wall hit mid-batch; pre-filtered the mechanical `count(*) > 1`
   duplicates -- Ubani, Union Bank of Switzerland, Unregular Pizza,
   Upside Pizza (6 rows), Uptaco, Urban Backyard, Urbana Cafe &
   Gallery, Utopia Bagels -- plus self-evident non-restaurant
   registrations skipped without spending research budget: UBS EMA 10
   West Catering, UBS EMA Cafe, UFT - Kitchen Works, UJA Federation,
   Union Square Events, Upstein Food Court, Upside Pizza/Softside, and
   the "Unit 1"-"Unit 9" registrations at 501 West 30th Street
   confirmed to be Mercado Little Spain's individual vendor-kiosk
   permits inside Hudson Yards). The research fork hit this session's
   WebSearch budget wall (a known recurring constraint, see batches
   61-64/73/74) but this time correctly stopped and reported back
   instead of guessing on the rest, and -- unlike the batch-65/135
   precedent -- honored the explicit no-commit instruction. Priced 19
   of the 27 it reached: Udon Lab ($16.00 Plain Udon), Udon St Marks
   ($13.75 Spicy Tuna Don), Ues. ($5.00 single scoop ice cream), Uka
   Omakase ($38.00 10-course lunch omakase), Ulivo ($10.00 Mortadella
   con Pistacchio), Uluh ($7.00 Scallion Pancake), Umami Sushi ($4.95
   Cucumber/Avocado Roll, own-site price over a $5.95-6.95
   delivery-platform listing), Ume ($5.50 Miso Soup), Uncle Jack's
   Steakhouse ($16.00 French Onion Soup), Uncle Lou ($8.50 HK-style
   Char Siu Lo Mein), Uncle Pauls Pizza NY ($4.25 cheese slice), Uncle
   Ray's ($16.80 Hainanese Pork Chop), Uncle Sam Pizza ($5.00 cheese
   slice), Uncle Ted's ($11.00 pan-fried pork dumplings), Uncle Tony's
   Pizza ($4.15 grandma slice), Underground Pizza ($4.50 plain cheese
   slice), Unglo ($17.00 Pia Goong fried shrimp spring roll), Unique
   Restaurant ($10.00 steamed pork dumplings), United Grocery & Deli
   ($4.00 one egg on a roll). One chain kept per the
   Manhattan-only-scope convention: Uncle Jack's Steakhouse (2nd
   location in Bayside, Queens, outside Manhattan). Eight skips: Uber
   (confirmed Uber's own corporate HQ cafeteria), Umami Asian Wok and
   Noodle (confirmed a JPMorgan Chase 270 Park Avenue tenant-cafeteria
   vendor), Uncle Charlie (ambiguous identity, no confident price),
   Uniqlo Coffee (confirmed beverage-only), United Chocolate Works
   (appears to be a seasonal Bryant Park market-kiosk vendor, not a
   fixed storefront here), United Palace (confirmed a theater venue,
   concession snacks only), University Center Cafe (confirmed The New
   School's own dining-commons facility, not confirmed public-access),
   Unlisted Rooftop Bar (a real food menu exists but no specific priced
   item found before the budget ran out). DB-verified totals after
   this batch: 2,005 independent businesses (2,280 priced spots; 3,111
   total hand-checked spots including chains).
   **Left for batch 137:** 23 real carryover candidates the fork never
   reached -- Upon the Palace, Upstairs / Bistango, Upstairs Bar,
   Uptown Bourbon, Uptown Crepes, Uptown Crepes II, Uptown Juice & Veg,
   Uptown Juice Bar, Uptown Poke, Uptown Wingz, Urban Cove Society &
   Kitchen, Urban Vegan Kitchen, Urbani Truffles, Uris Blue Java
   (Columbia University), USA Brooklyn Delicatessen, UT 47 Kitchen &
   Bar, UT47 Manhattan, Utopia Diner, Utopia Kitchen & Lounge, Utsav
   Festive India Restaurant, Utshob, Uva, Uva Next Door -- including
   three still-unresolved near-identical-name pairs needing an
   ownership check (Uptown Crepes/Uptown Crepes II; UT 47 Kitchen &
   Bar/UT47 Manhattan; Uva/Uva Next Door). Per the batch-73 lesson,
   don't retry WebSearch mid-session on these -- continue in a
   genuinely fresh session, or fall back to WebFetch-only with extra
   scrutiny if staying in this one.
   **Batch 137 hit a new failure mode before any research happened:**
   the background-agent dispatch returned a completed task with zero
   tool calls and a response that just restated the task back ("I'll
   apply and commit the results once it reports back") instead of
   doing any research -- the same silent-no-op pattern noted as a risk
   in batch 135's session. Didn't retry the dispatch; did the research
   directly in the main session instead (fresh session, no WebSearch-
   budget issues). All 23 carryover candidates were resolved. All
   three flagged ownership pairs turned out to be genuine single-
   ownership clusters -- skipped all six: Uptown Crepes/Uptown Crepes
   II (the "II" naming itself, plus identical branding across delivery
   platforms, taken as sufficient evidence of one brand, two
   addresses); Uva/Uva Next Door (confirmed via East Side Feed/Patch
   coverage -- both owned by Massimo Lusardi, sister restaurants);
   and UT 47 Kitchen & Bar/UT47 Manhattan, which turned out to be a
   different shape than the other two pairs -- not two locations of
   one brand, but the *same single restaurant* registered twice under
   two different DOHMH addresses for the same corner building (683 9th
   Avenue and 358 West 47th Street meet at the same corner; same owner
   Mi Young Yu, identical "since 2018" history and description on
   every source) -- priced once under UT 47 Kitchen & Bar, skipped the
   UT47 Manhattan registration as the duplicate. A fourth hidden-chain
   pair surfaced that wasn't one of the three originally flagged:
   Uptown Juice & Veg (52 E 125th St) and Uptown Juice Bar (2524 Adam
   Clayton Powell Jr Blvd) are both run by the same Harlem
   juice-bar operator (David/Davie Simmons, per Crain's and Harlem
   EatUp coverage) -- both skipped. Two more skips on venue-type/
   confirmability grounds, not chain concerns: Uris Blue Java
   (Columbia University's own campus dining facility, same reasoning
   as University Center Cafe in batch 136) and Urbani Truffles (a
   ticketed truffle-tasting-room/test-kitchen concept, not a walk-in
   restaurant with a standing menu). Three more skipped for lacking
   any confirmable food-item price: Upstairs Bar (a karaoke bar with
   food mentioned in reviews but no specific priced item found),
   Uptown Bourbon ("little to no menu" per its own coverage). Priced
   the other 12: Upon the Palace ($16.00 Pork Dumplings -- some
   delivery platforms still carry an older "Mogao Palace" slug for the
   same 319 Greenwich Street address, a 2024 rebrand per Tribeca
   Citizen, but the current-name listings corroborate the price),
   Upstairs / Bistango ($11.00 Romano Salad, pricing the ground-floor
   Bistango side of this single two-concept registration), Uptown Poke
   ($13.99 Veggie Sunset bowl), Uptown Wingz ($10.99 6pc wings a la
   carte), Urban Cove Society & Kitchen ($14.00 Marinated Olives &
   Feta), Urban Vegan Kitchen ($15.00 Garlic Broccoli -- its sister
   Urban Vegan Roots is in Queens, kept per the Manhattan-only-scope
   convention, same logic as Uncle Jack's Steakhouse), USA Brooklyn
   Delicatessen ($7.95 Sicilian Margherita Pizza slice), UT 47 Kitchen
   & Bar ($22.95 Turkey Bacon Eggs Benedict), Utopia Diner ($11.70
   Grilled Cheese Sandwich), Utopia Kitchen & Lounge ($12.00 Caribbean
   Chicken Wings), Utsav Festive India Restaurant ($9.00 vegetarian
   lunch box), and Utshob ($8.99 Chicken Over Rice). DB-verified totals
   after this batch: 2,017 independent businesses (2,292 priced spots;
   3,123 total hand-checked spots including chains). 46 pytest still
   green.
   **Left for batch 138:** no carryovers -- derive a fresh slice from
   the DB row right after "Utshob."
   **Batch 138 covered "V & T Pizzeria" through "Village East Cinemas"**
   (53 candidates, 10 pre-filtered as mechanical `count(*) > 1`
   duplicates: Van Leeuwen Ice Cream, Vanessa's Dumpling House,
   Vanguard Wine Bar, Vanilla Gorilla Cafe, Variety Coffee Roasters,
   Vegan Grill, Venchi, Vesuvio Bakery, Village Creperie, Village
   Square Pizza). Did the research directly in the main session again
   (no background-dispatch attempt this batch, given batches 134/135/
   137's track record). Priced 36, skipped 11 (updated net figures
   below reflect two corrections made during this batch, not 36 raw
   adds -- see next paragraph).
   **This batch's candidate query had a bug that produced two real
   data-correctness findings, not just research misses:** the query
   selected every `count(*) = 1` name after "Utshob" without excluding
   names already `price_source = 'hand_checked'` -- so six names
   already priced in a much earlier (pre-alphabetical, "well-known
   names") batch came up again as if new: Veniero's Bakery, Via
   Carota, Via Quadronno, Vic's, Victor's Cafe, and Villa Berulia.
   Fresh research produced different prices for all six (the original
   entries are the correct ones to keep -- re-confirmed each is still
   a real single confirmable item, just not the same item this
   session's search happened to surface); the newly-added duplicate
   dict keys were removed before committing, keeping the original
   entries untouched (Python's dict literal would have silently kept
   only the *last* occurrence, which would have overwritten a correct
   existing price with an unrelated new one -- caught by grepping for
   duplicate keys across the whole file before applying, not by
   accident). Separately, Veselka -- also already priced from that
   same early batch, at $12.00 -- turned out in this batch's research
   to now have a second active Manhattan location (Veselka Grand
   Central), which the original research never found. Removed the
   stale entry and reset its DB row back to `price_source='unknown'`
   rather than leaving a now-known-wrong price in place. **Lesson for
   future batches:** the candidate-generation query must filter out
   `price_source = 'hand_checked'` names, not just `count(*) = 1` --
   otherwise already-priced businesses keep resurfacing as
   "candidates," and a careless merge could silently overwrite a
   correct price with a worse one. **Also discovered, not caused, this
   batch and left unfixed (out of scope for today, flagged for a
   future batch):** a `grep` for duplicate dict keys across the whole
   file turned up six *pre-existing* duplicates unrelated to the V
   range -- The Little Owl, The Odeon, The Polo Bar, The Russian Tea
   Room, Sushi Nakazawa, Sylvia's -- each defined twice with two
   different prices, meaning the dict literal is silently using
   whichever occurrence comes last and ignoring the other. Needs a
   dedicated pass to determine which of each pair's two prices is
   correct (same kind of check just done for the six V-range
   duplicates above) before trusting either one.
   **Of the 11 skips:** three ownership-group chain confirmations (Veeray
   Da Dhaba and Veerays share the same ownership group per The
   Infatuation's own description of Veerays as "from the people behind
   Veeray Da Dhaba" -- skipped both, same same-group-different-brand
   logic as the Masseria cluster in batch 76; Venchi Chocolate & Gelato
   is the same global Venchi chain already excluded under the plain
   "VENCHI" name); one duplicate-registration case resolved the same
   way as UT47 in batch 137 (View Lounge and View Restaurant share the
   identical 1535 Broadway address -- the Marriott Marquis's revolving
   48th-floor restaurant and its bar/lounge side, one venue registered
   twice -- priced once as View Restaurant); Veselka (see above); and
   five skips for ambiguous identity or no confirmable food price: V
   Belveoere (conflicting listings -- a "Belvedere Lounge" shown
   closed at the same address alongside a differently-named sushi
   bar/restaurant corporation, no reliable single business/price to
   use), Verve (853 Broadway resolves to a Capital One Cafe that pours
   Verve-brand coffee, not a standalone restaurant named Verve), Vested
   (resolves to a PR/marketing firm at that address, not a restaurant),
   Victoria! (a cocktail bar with no food item found), Victory Cafe
   (Armory Track) and Village East Cinemas (no specific confirmable
   item price found for either, despite both having some real food
   service).
   **Of the 36 priced:** V & T Pizzeria ($4.50 Tossed Fresh Salad), Val
   Pizza ($5.50 cheese slice), Valbella At The Park ($35.00 Bucatini
   all'Amatriciana), Valerie ($18.00 Valerie's Classic breakfast),
   Valhalla ($8.00 Grilled Hot Dog and Hand-Cut Fries), Valla Table
   ($12.00 Chicken Satay), Vallarta Tropical ($16.00 Tacos de Pollo),
   Van Cafe ($4.25 Shrimp Noodles), Van Da ($8.00 Banh Beo), Vanderbuilt
   Market - Bars & Eateries / Bello Angelo ($4.50 Margherita cheese
   slice -- this DOHMH row is specifically the Bello & Angelo Pizza
   vendor inside the Vanderbilt Market food hall, not the food hall as
   a whole), Vatan ($45.00 current all-you-can-eat prix fixe), Vegan On
   The Fly ($5.99 fries), Vegano Fish Market & Restaurant ($9.00
   Shrimps Sweet Chilli Sauce), Velvet Cowboy ($5.00 flat, every food
   item), Velvette Espresso Bar ($3.50 straight espresso), Verde
   ($24.00 Salmon Tartare -- a distinct business from the unrelated
   Verde on Smith in Brooklyn), Verlaine ($7.00 Summer Rolls),
   Veronica's Cafe ($7.00 Beef Hamburger), Vers ($8.00 Deviled Eggs),
   Versa ($10.00 Hot Steel Cut Oat & Quinoa Cereal), Very Fresh Noodles
   ($15.25 Very Spicy Vegan Dan Dan), Vestry ($12.00 tuna appetizer),
   Vezzo ($15.00 9" plain pizza), VFC Kitchen Chinese Food ($5.15
   Wonton Soup), Via Della Pace ($10.00 Bruschette Romana), Via Toscana
   ($12.00 Meatball appetizer), Viand Cafe ($13.25 Grilled Cheese) and
   Viand Coffee Shop ($5.15 plain Beefburger -- a separately registered
   "Viand"-branded diner at a different UES address with no shared
   ownership found, priced independently), Victoria's Secret Champagne
   Bar ($8.00 XL Chocolate Chip Cookie -- a genuine walk-in-welcome
   cafe/bar inside the 5th Avenue flagship store, same public-access
   logic as MO Lounge in batch 78), Vida Verde ($10.00 Chips & Salsa),
   Viet Spot ($7.50 Summer Rolls), Vietnaam ($11.56 Shrimp Summer
   Roll), Villa Fresh Italian Kitchen ($4.95 Neapolitan cheese slice --
   a real national mall-food-court chain, but its only active
   Manhattan location, matching the Port Authority Bus Terminal
   address exactly -- Manhattan-only-scope convention, same logic as
   Uncle Jack's Steakhouse), Villa Mosconi ($10.00 Assorted Cold
   Antipasto), Village Chicken and Burger ($6.99 4 Chicken Wings with
   Fries). DB-verified totals after this batch: 2,052 independent
   businesses (2,327 priced spots; 3,158 total hand-checked spots
   including chains, net of the Veselka removal). 46 pytest still
   green.
   **Batch 139 covered "Village Square Pizza - Upper West Side"
   through "Wayback Burgers," pricing 42 of 64 candidates.** Filtering
   the candidate query by `price_source != 'hand_checked'` from the
   start (the batch-138 fix) worked -- zero already-priced names
   resurfaced. A background research fork failed outright on an
   account-wide rate limit before doing any research; the research was
   done directly in the main session instead, same fallback as batches
   136-138. One genuine duplicate-DOHMH-registration case: "Wano" (a
   casual izakaya) and "sushi AMANE" (a Michelin-starred omakase
   counter) are two real, unrelated, currently-operating businesses
   sharing one DOHMH row at 245 East 44th Street -- priced once, under
   the cheaper/more-accessible Wano side. One sibling-closure case:
   "Wat's On Your Plate" (513 W 145th St) is confirmed closed; its
   sibling "Wat's On Your Plate 2" (641 Malcolm X Blvd) is still active
   -- priced the survivor only. One spelling-variant match, same
   close-enough convention as Moc Mac (batch 78): "Viva La Crepes &
   Café" (our DOHMH spelling) resolves to the identical 958 Lexington
   Avenue address as "Vive La Crepe" on delivery platforms. One real
   chain confirmed and skipped: Village Square Pizza - Upper West Side
   / Village Square Pizza II (5+ Manhattan locations). One chain kept
   per the Manhattan-only-scope convention: Wayback Burgers (295 7th
   Avenue is its only active Manhattan location). Notable venue-type
   skips: Village Vanguard (confirmed no food service in 25 years),
   two Virgin Hotel event/bar spaces, Virgo (nightclub, cover charge,
   no food), Viva Events & Catering (catering company, no storefront),
   Vivid Cabaret (has a real priced food menu but is an
   admission/cover-charge adult venue, not standard walk-in access),
   Walter Kerr Theatre (concessions only), Watches of Switzerland (a
   retail jewelry store, not a food business), Wall and Water Lounge
   (confirmed closed), W - Times Square (Employee Dining) (employee
   cafeteria), plus several confirmed drinks-only bars and a couple of
   no-confirmable-match names. Full detail in AI_LOG.md's batch-139
   entry. DB-verified totals after this batch: 2,094 independent
   businesses (2,369 priced spots; 3,200 total hand-checked spots
   including chains). 46 pytest still green.
   **Batch 140 covered "Wayla / Little Wayla" through "Winnie's Bar,"
   pricing 30 of 64 candidates.** Local Supabase had stopped between
   sessions, restarted before querying. A background research fork
   completed normally this time (batch 139's fork had failed on an
   account-wide rate limit). A dense cluster of 10 corporate/law-firm
   employee-dining registrations were skipped outright: Weil Catering
   Kitchen, Weil Gotshal & Manges, three Durst-brand registrations
   (Well & By Durst (Store #151)/Cafe 64/plain), three Wells Fargo
   bank-branch registrations, two White & Case registrations, and
   Wilmer Hale. One duplicate-DOHMH-registration case (Whoopie Company
   / Whoops!, identical 42 West 42nd Street address -- priced once).
   One chain confirmed across two separate DB rows: Whitman's and
   Whitmans are the same burger chain (3 Manhattan locations including
   one not in our DB at all) -- both skipped despite each
   independently reading `count(*) = 1`. Two address-mismatch skips
   (White Olive, White Noise), same caution as Mira/Massawa/Morgan
   Cafe. Wetzel's Pretzels was skipped despite being a real,
   Manhattan-only-scope-eligible chain location, because the only
   price found was a hedged range ($5.99-$7.49), not one confirmed
   number -- this project treats a range as a guess, not a confirmed
   price. Full detail in AI_LOG.md's batch-140 entry. DB-verified
   totals after this batch: 2,124 independent businesses (2,399 priced
   spots; 3,230 total hand-checked spots including chains). 46 pytest
   still green.
   **Batch 141 covered "Winnie's Jazz Bar" through "Yara," pricing 32
   of 64 candidates.** Confirmed several chain clusters hiding behind
   near-identical or same-exact names: Wogies/Wogies Bar & Grill (2
   Manhattan locations), Xing Fu Tang EDGE/Ktown (2 locations, a
   well-known bubble-tea chain), Wondeen Stroopwafels/Wondereen
   Stroopwaffels (same brand, a seasonal pop-up plus a permanent Grand
   Central location), Wokuni (2 Manhattan locations despite one
   exact-name row reading `count(*) = 1`), and Xe May/Xe May Sandwich
   Shop (2 locations) -- all skipped. One shared-ownership
   multi-storefront case (Wondee Siam/Wondee Curry & Noodle) skipped
   out of the same caution as the Momoya/Mole clusters. One
   name-discrepancy skip (Yan Kee Beefjerky now operates as "Ling Kee
   Beef Jerky" at the same address -- not confirmed closely enough to
   trust). One drink-only-price skip (Wolfe Tone's Pub & Kitchen's only
   confirmed price was a beer, no food item found, consistent with the
   project's "must be food" rule). One shared-address pair confirmed as
   two genuinely unrelated businesses rather than a duplicate
   registration: Wolf Forest (cafe) and Yao Modern Cantonese Cuisine
   (fine dining) both sit at 213 Pearl Street. Full detail in
   AI_LOG.md's batch-141 entry. DB-verified totals after this batch:
   2,156 independent businesses (2,431 priced spots; 3,262 total
   hand-checked spots including chains). 46 pytest still green.
   **Batch 142 covered "Yard House #8389" through "Zara Express,"
   pricing 35 of 64 candidates.** Context had been cleared between
   sessions; the task was reconstructed cold from this file's and
   AI_LOG.md's own carryover notes rather than from conversation
   memory. Two shared-address pairs confirmed as genuinely separate
   co-located businesses, same pattern as Wolf Forest/Yao (batch 141):
   Yia Yia and York Coffee and Creperie both sit at 404 East 69th
   Street. One weak-source price kept because corroborated: Yung Sun
   Seafood Restaurant's $0.70 taro cake came from a TikTok food-review
   post citing the menu, cross-checked against a Tripadvisor listing.
   Several chain clusters confirmed and skipped, including two
   same-brand near-spelling pairs (Yunnan Rice Noodle/Yunnan Rice
   Noodle House; Yono Sushi/Yono Sushi by BondSt) and one restaurant
   group membership (Yoko-Cho, part of the multi-location Suki Desu
   group). Full detail in AI_LOG.md's batch-142 entry. DB-verified
   totals after this batch: 2,191 independent businesses (2,466 priced
   spots; 3,297 total hand-checked spots including chains). 46 pytest
   still green.
   **Batch 143 covered "Zara Pizza" through "ZZ Clam Bar," pricing 17
   of 37 candidates -- the alphabet's final tail, exactly as batch 142
   predicted.** Context had been cleared between sessions again;
   reconstructed cold from this file's and AI_LOG.md's carryover notes.
   Three same-brand-name clusters flagged in advance were all resolved
   via real ownership research, same pattern as Momoya/Mole (batches
   78-79): Zia Maria/Zia Maria Little Italy (same brand site markets
   both as "Two Locations, One Family"), Zutto/Zutto Japanese American
   Bar (same chef/owner pair, the second a 2022 expansion of the
   first), and Zoi Mediterranean Cuisine/Zoi Mediterranean Cuisine-Ten
   11 Lounge (same ownership group, plus the 2nd Ave location
   independently closed) -- all six skipped. One judgment call against
   the research fork's own recommendation: Zinc (a historic Greenwich
   Village jazz club/bar) does serve a real priced food item, but the
   fork itself flagged a cover charge and drink minimum -- excluded per
   the standing Vivid Cabaret (batch 139) convention that a cover/
   drink-minimum requirement isn't standard walk-in access even when
   food is technically served. Full detail in AI_LOG.md's batch-143
   entry. DB-verified totals after this batch: 2,208 independent
   businesses (2,483 priced spots; 3,314 total hand-checked spots
   including chains). 46 pytest still green.
   **This closes out the alphabetical pass -- no candidates remain
   after "ZZ Clam Bar."** The slow single-location-independent pass
   (open issue #1) needs a new, non-alphabetical strategy for any
   future batch: re-scanning skipped/ambiguous names from earlier
   batches (duplicate-registration calls, flagged-but-unresolved
   owner-cluster risks like Moonstruck Eatery from batch 80, or names
   excluded only for a weak/missing price that a different search might
   now surface) is the most promising direction, not a fresh
   alphabetical tail.
   **Next session (no new batch, a cleanup pass instead) resolved
   open issue #10's six duplicate `PRICES` keys** (The Little Owl, The
   Odeon, The Polo Bar, The Russian Tea Room, Sushi Nakazawa, Sylvia's)
   rather than starting the non-alphabetical research strategy above —
   a smaller, already-well-scoped item was available, so it was picked
   up first. Business/spot counts unchanged (2,208/2,483) since the
   kept entry in each pair was already the one being applied. See
   AI_LOG.md for which entry was kept and why. **Still not re-verified
   against a live DB** (no local Supabase/`uv` in that session) — the
   non-alphabetical research pass above remains the next real
   next-step.
   The full batch-by-batch research narrative —
   including the strategy shifts (alphabetical scan -> targeting
   well-known names -> a budget-first strategy from batch 47 -> an
   additional Manhattan-only focus from batch 57, ahead of the
   2026-11-04 Manhattan-only pivot that then removed the 84
   non-Manhattan businesses found in batches 1-56/58/59) and every
   skip/no-price reason researchers hit along the way — lives entirely
   in `AI_LOG.md` now (one dated entry per batch), not duplicated here.
5. ~~Replace the stock `/` homepage with real MetroBite content.~~ —
   done, see AI_LOG.md.
6. Usability test with ~10 classmates per the proposal's success
   criteria (search accuracy can now be measured with
   `app.evals.search_accuracy`, added 2026-11-30); track pass/fail against all 5 stated criteria (speed,
   search accuracy ≥45/50, zero invented meal-plan places, report in
   <15s, automated coverage of sign-up/search/favorite/meal-plan).
7. ~~Decide on and execute real hosting~~ — done 2026-11-17 (Vercel,
   Render, hosted Supabase); see "Status as of 2026-11-30" at the top.
8. Final report: pull directly from `AI_LOG.md` for the "where AI
   helped / where we had to fix it" section — don't reconstruct it
   from memory, the log already has the specifics dated and sourced.

Stretch goals from the proposal's risk plan (only after all must-haves
above are solid): alerts for new spots/deals, photos, student
discounts.
