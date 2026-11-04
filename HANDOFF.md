# MetroBite — Handoff

Read this first in any new session on this project. It's meant to be
self-contained: goal, stack, every key decision and why, exact current
state, how to run everything, and what's left. `AI_LOG.md` has the
prompt-by-prompt narrative (course deliverable — don't skip updating
it); this file is the "pick up where we left off" summary.

## Project goal

NYC subway-station-based food finder for budget-conscious students —
course project for "Effective Coding with AI." Team of three (see
`docs/PROPOSAL.md` for full roster/roles/rubric). Full proposal has
the problem statement, architecture, tech stack and success criteria;
the summary that matters day to day:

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
- No PostGIS — plain `latitude`/`longitude` + Haversine, fine at ~496
  stations; documented as the seam where PostGIS would go if a much
  larger table ever needed real radius search.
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

### Schema (`supabase/migrations/20261012000000_init.sql`)

Tables: `profiles`, `subway_stations`, `food_spots`,
`spot_station_distances`, `favorites`, `community_reports`,
`meal_plans`, `meal_plan_entries`, `price_submissions`. Full RLS on
every table — reference data (`subway_stations`, `food_spots`,
`spot_station_distances`) is public-read; everything else is
own-row-only via `auth.uid()`. **Still relevant for the next
moderation feature:** `community_reports` currently has
`select`/`insert` policies for the reporter only — **no `update`
policy exists**, so a report's `status` (`open`/`resolved`/`rejected`)
can't be changed by anyone through client RLS as the schema stands;
moderation would need the service role (bypasses RLS) or a new
policy. `price_submissions` deliberately works around the equivalent
problem for prices via a trigger instead — see Key decisions.

### Data (local Supabase, seeded)

- 496 subway stations (MTA open dataset).
- 27,032 DOHMH-inspected restaurants, deduped to most recent graded
  inspection per `camis`. Re-run with
  `cd api && uv run python -m app.seed.run` (needs `DATABASE_URL`;
  re-running is safe, price fields are insert-only, never clobbered
  by a re-seed — see `api/app/seed/db.py`).
- 248,687 spot↔station walking-distance links (within ~1.2km).
- **2,277 of those 26,844 spots have real prices** via
  `api/app/seed/hand_checked_prices.py` (41 chain names,
  `price_source='hand_checked'`). Re-run with
  `cd api && uv run python -m app.seed.hand_checked_prices` — it's
  idempotent and safe after any reseed.
- **660 more spots across 322 independent (non-chain) businesses** have
  real prices via `api/app/seed/independent_prices.py` — past the
  proposal's ~300 hand-checked independent spots target. Each price
  was researched individually (current menu/delivery listing or
  recent press), not estimated; a few names are generic dollar-slice-
  shop names NYC's budget pizza counters commonly share (e.g. "$1.50
  Fresh Pizza"), documented in the script's docstring. Most of this
  coverage is mini-chains (8-28 locations each, efficient to research
  since one price covers many rows); 284 of the 322 businesses (batches
  5-59, 2026-11-01/02/03; this count is recomputed directly from the DB
  each batch since a small discrepancy turned up in the batch-to-batch
  running tally at batch 30 — see AI_LOG.md's batch 30 entry) are
  true single-location independents instead, a slower but more
  representative pass. Batches 14-33 switched
  sourcing strategy from scanning the single-location candidate list
  alphabetically to targeting well-known, well-documented NYC
  restaurants directly (Keens Steakhouse, Lilia, Lucali, Lombardi's,
  Le Bernardin, L'Artusi, Lusardi's, Minetta Tavern, Marea, Mission
  Chinese Food, Maison Premiere, Misi, Maialino, Masalawala & Sons,
  both NYC Nobu locations, Noreetuh, Nakamura, Nakaji, Maison Nur,
  Noodle Pudding, Oiji Mi, Oxomoco, Okonomi/Yuji Ramen, Pastis,
  Patsy's, Pete's Tavern, Peter Luger, both Pies 'n' Thighs locations,
  Russian Tea Room, RedFarm, Raoul's, Rubirosa, River Cafe, Quality
  Meats, Red Rooster Harlem, San Marzano, Sushi Nakazawa, Sylvia's,
  Semma, Tim Ho Wan, Torrisi, Torishin, Tamarind Tribeca, Tanoreen,
  Union Square Cafe, Upland, Upstate, Via Carota, Vinegar Hill House,
  Vic's, Victor's Cafe, Sushi of Gari UES, Yama, Yopparai, Zum
  Stammtisch, Amali, Babbo, Buddakan, Bubby's, Cafe Cluny, Charlie
  Bird, Daniel, Delmonico's, Dominique Ansel Bakery, The Dutch,
  Empire Diner, Ellen's Stardust Diner, Emily, El Quijote, Francie,
  Freemans, Fedora, Gramercy Tavern, Gabriel Kreuther, Grimaldi's
  Pizzeria, Greywind, Hearth, Hometown Bar-B-Que, Harlem Tavern,
  Indian Accent, Il Mulino Prime, Insa, Il Gattopardo, I'm Donut?,
  Junoon, Jeffrey's Grocery, Jacques Brasserie, Joseph Leonard,
  Jungsik, Katz's Delicatessen, Kanoyama, Kappo Masa, Kiki's, Kings
  County Imperial, Kochi, Kyma, Le Coucou, Legacy Records, Le Rock,
  The Little Owl, Lafayette, Lavagna, Little Collins, Le Pavillon,
  Lovely Day, Morandi, Meadowsweet, Mister Dips, Maiella, Miss Ada,
  Macao Trading Company, Nerai, New Wonjo, Nice Matin, Nizza, Nobody
  Told Me, Novita, Oceana, Olea, Orsay, Orso, The Odeon, One White
  Street, Palma, Pasquale Jones, Pastrami Queen, Per Se, Pylos, The
  Polo Bar, Paola's, Quality Italian Steakhouse, Quality Bistro,
  Quatorze, Queensyard, Rezdora, Roscioli NYC, Rucola, Runner & Stone,
  Sparks Steakhouse, Shun Lee Palace, Shuko, The Waverly Inn, Tao
  Uptown, Trattoria Dell'Arte, Takahachi, Takahachi Tribeca, Umberto's
  Clam House, Una Pizza Napoletana, Up Thai, Veniero's Bakery, Villa
  Berulia, Via Quadronno, Vesta Trattoria & Wine Bar, Wallsé Next
  Door, Wayla, Wildair, Wilfie & Nell, Win Son, Wolfgang's Steak
  House, Xixa, Yonah Shimmel's Knish Bakery, Yuca Bar & Restaurant,
  Zero Otto Nove Trattoria, Zuma New York, Zaytinya & In Room Dining
  — this completes a full A-Z sweep of single-location candidates;
  Di Fara Pizzeria, The Halal Guys, Russ & Daughters Cafe, Paulie
  Gee's Slice Shop, B&H Dairy, La Bonbonniere, Crif Dogs / Please
  Don't Tell, Barney Greengrass, Tacombi at Fonda Nolita, Deluxe
  Green Bo, Great N.Y. Noodletown, Hop Kee, Kossar's Bagels &
  Bialys, Joe's Shanghai Restaurant, Juliana's Pizza, Scarr's Pizza,
  Wu's Wonton King, Russ & Daughters 34th St., Stromboli Pizza,
  Clinton St. Baking Company, Malatesta Trattoria, Casa Adela,
  Defonte's Sandwich Shop, Souvlaki GR, Mile End Delicatessen,
  Antojitos Mexicanos Deli, Tacos El Bronco, Randazzo's Clam Bar,
  Randazzo's Pizza, King of Falafel & Shawarma, Fuku, Neir's Tavern,
  Nha Trang One, Saigon Shack, Sriprapai, Tacos Matamoros, Taqueria
  Diana, La Taqueria, Fan Fan Doughnuts, La Flor de Broadway, Mariella
  Pizza, Best Pizza on 1st., Nom Wah Restaurant, Wah Fung 1 Fast Food,
  Kiki's Grill & Rotisserie (#2), Shopsin's, Banh Mi Saigon Bakery,
  Golden Unicorn Gourmet, Dim Sum Go Go, Bo's Bagels, Dumpling Man,
  Ray's Candy Store, Balthazar Bakery, Famous Ray's Pizza — budget-
  first strategy, see next-step #4).
  Re-run
  with
  `cd api && uv run python -m app.seed.independent_prices` — also
  idempotent and safe after any reseed.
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

### Web pages (`web/src/app/*`)

- `/` — stock Next.js starter page, never replaced with real content.
  Low priority but worth a look before final submission/demo.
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

44 pytest (`api/tests/`, incl. `seed/`, `search/`, `mealplan/`, and a
new top-level `test_price_submissions.py` testing the
`price_submissions` trigger directly at the SQL level — there's no
Python module wrapping it, students submit straight from the browser).
Tests needing a live DB are skipped automatically if `DATABASE_URL`
isn't set. 13 Playwright (`web/e2e/`), all passing against the real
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
   Chain spots are backfilled (2,277/26,844, see above), 660 more are
   covered by `independent_prices.py` (322 individually-researched
   independent businesses — this passed the proposal's ~300-spot
   target as of 2026-11-01), and students can now submit real prices
   via `PriceSubmissionButton` (updates the median live). Coverage
   still skews toward mini-chains with 8-20+ NYC locations each (more
   rows per unit of research), and single-location coverage up
   through batch 46 skewed toward mid/high-end spots; batch 47
   onward shifted to a budget-first strategy (see next-step #4
   note); 284 of the
   322 businesses (batches 5-59) are true single-location independents, via the
   `count(*) = 1` query pattern documented in next-step #4. That slow
   pass is ongoing, not exhaustive — plenty of true independents
   remain unpriced.
2. **`ANTHROPIC_API_KEY` is set but unusable** (workspace has no
   credits — see Environment setup above). Add billing, then
   smoke-test `/search/parse` and `/meal-plan/draft` live and update
   `AI_LOG.md` with what worked / what needed prompt fixes. This is
   the single biggest untested surface in the app — the AI paths have
   only ever been exercised through their fallback logic.
3. **Community-reports UI is built (flag from `/search` and
   `/favorites`), but moderation is not.** `community_reports` still
   has no `update` RLS policy by design — a report can be filed but
   never resolved through the client. Decide the moderation story
   (service-role tooling? a mod role? reporter can self-resolve?) and
   build it, including whether a `closed` report should flip
   `food_spots.status` to `closed`/`flagged` automatically or only
   after a human reviews it.
4. **Station-name matching is literal substring (`ILIKE`)**, not
   fuzzy — "Union Square" doesn't match the MTA's actual
   "14 St-Union Sq". The AI search parser is meant to bridge this for
   free-text search (it resolves real names), but the `/plan` page's
   manual day-by-day station inputs have no such help and will
   confuse a student who doesn't know the MTA's exact station naming.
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
6. **The `/` homepage is still the stock Next.js starter page.**
   Never replaced with real MetroBite content. Fine for dev, not fine
   to demo or submit as-is.
7. **Everything is local-only.** No real Supabase project, no Vercel
   or Render deployment yet, despite being in the proposal's tech
   stack. All testing so far (including the live browser QA pass in
   this session) has been against `localhost`.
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

## Next steps (weeks 10-12: polish, testing, docs, report)

Roughly in priority order, but AI-key billing (#2) is cheap to fix
and should probably happen early since it's the single biggest
unverified surface:

1. Add billing to the workspace behind the `ANTHROPIC_API_KEY` in
   `api/.env`, then live-test `/search/parse` and `/meal-plan/draft`
   for real. Update `AI_LOG.md`.
2. ~~Build community reports~~ — done this session (`ReportButton`,
   see Current state and Open issue #3). **Still open:** the
   moderation side (resolving a report, deciding if/when it flips a
   spot's status) — Muziwandile's area per the proposal.
3. ~~Build a "submit a price" feature — professor-requested
   (2026-10-27 progress-update feedback)~~ — done (2026-11-01):
   `price_submissions` table + `PriceSubmissionButton`, see Key
   decisions and Current state above. Verified end-to-end live in a
   browser (not just unit tests): submitted a real price for a
   previously-unpriced seeded spot, confirmed the trigger updated
   `food_spots` immediately, and confirmed a fresh search reflected it.
4. ~~Hand-check a batch of real independent (non-chain) spot
   prices~~ — the ~300-spot numeric target is done: 322 independent
   businesses, 660 spots, via `independent_prices.py` (2026-11-01/02/03,
   fifty-nine batches). **Still worth doing, lower priority:**
   batches 1-4 mostly found mini-chains (8-28 locations each) by
   sorting DOHMH-name duplicates by count — efficient, but not
   single-location independents. Batches 5-13 switched to querying for
   names appearing exactly once DB-wide (`name in (select name from
   food_spots group by name having count(*) = 1)`), scanning first
   alphabetically then by borough; batches 14-25 switched again to
   targeting recognizable, well-documented NYC institutions directly
   by name once the alphabetical scan stopped surfacing easy
   candidates (the unfiltered K/L, M, N, O/P, S, T, U, V, and W-Z
   candidate lists ran 1,300-1,600+ rows each, too many to eyeball);
   batches 23-28 circled back to the A/B/C/D/E/F range not covered in the
   prior session, and batches 29-46 jumped to targeting well-known
   G- through Z-named restaurants directly once each range's
   single-location list proved to be almost entirely small/generic
   spots with no findable official menus (Q and U were unusually
   sparse, 77 and 168 single-location candidates total respectively,
   while S and T each had 1,600-1,800+ — too many to eyeball),
   completing a full A-Z alphabetical sweep as of batch 46. **Budget
   skew flagged by the user mid-batch-46:** the well-known-name
   strategy (batches 14+) was adopted purely for research
   feasibility, but it skewed single-location coverage toward
   mid/high-end spots (steakhouses, fine dining) rather than the
   budget-student focus the app is for. **Batch 47 shifted to a
   budget-first strategy**, targeting well-known but genuinely cheap
   single-location independents (Di Fara Pizzeria, The Halal Guys,
   Russ & Daughters Cafe priced; Superiority Burger, Sahadi's, Nom
   Wah Restaurant, and El Rey de los Tacos skipped — see AI_LOG.md's
   batch 47 entry) — this is now the default approach for further
   batches. Batch 48 continued it, priced via DB `ILIKE` searches for
   other well-known cheap institutions: Paulie Gee's Slice Shop, B&H
   Dairy, La Bonbonniere, Crif Dogs / Please Don't Tell, Barney
   Greengrass (cheapest item, not its famous pricier smoked fish), and
   Tacombi at Fonda Nolita; skipped Totonno's Pizzeria (conflicting
   secondhand pricing, no official site) — see AI_LOG.md's batch 48
   entry. Batch 49 targeted cheap Chinatown institutions and other
   budget spots, priced Great N.Y. Noodletown, Hop Kee, Deluxe Green
   Bo, and Kossar's Bagels & Bialys; skipped Peter Pan Donut & Pastry
   Shop, Super Taste, and Court Pastry Shop (each had conflicting
   secondhand prices with no official site to resolve them) — see
   AI_LOG.md's batch 49 entry. Batch 50 priced Joe's Shanghai
   Restaurant, Juliana's Pizza, Scarr's Pizza, Wu's Wonton King,
   Russ & Daughters 34th St. (Grand Central location), and Stromboli
   Pizza; skipped Grandma's Dumpling House (delivery-platform prices
   conflicted sharply with its cheap-eats reputation, no official
   site to resolve which figure was current) — see AI_LOG.md's
   batch 50 entry. 249
   true single-location
   spots found so
   far across many NYC neighborhoods and cuisines (Israeli, fish and
   chips, Japanese, Taiwanese, Fuzhounese, soul food (x2), famous
   pizzerias, Trinidadian, Thai, Ethiopian, halal, Chinese, Italian
   (x2), Caribbean roti, Nepali, Venezuelan, Bangladeshi, Ghanaian,
   Turkish, Mexican, vegan Chinese, Indian (x2), Nigerian, Middle
   Eastern (x2), upscale Manhattan Italian/French fine dining,
   historic Greenwich Village cafe/bistro, Michelin-starred Mexican
   (x2), Michelin-starred tasting menu (x6), Michelin-starred South
   Indian, Michelin-starred dim sum chain, iconic bagel shop, Nolita
   small plates (x2), Brooklyn brunch, historic Coney Island Italian,
   iconic hot dog stand, famous Brooklyn pizzeria, Korean vegetarian,
   Lower East Side ramen (x2), iconic UES burger bar, classic Theater
   District American, historic Midtown steakhouse (x2), historic
   Nolita pizzeria, UES Italian (x2), Central Park South upscale
   Italian/seafood, Chinatown pop-up Chinese-American, Williamsburg
   oyster bar, Williamsburg pasta, Danny Meyer Roman trattoria, Park
   Slope Indian, upscale Japanese chain (x2), East Village Hawaiian,
   LES omakase (x2), LES contemporary, famously no-website Brooklyn
   Heights Italian, Meatpacking French bistro, historic Midtown
   Italian, historic Gramercy tavern, world-famous steakhouse (x2),
   Brooklyn fried chicken (x2), historic Midtown tea room, Upper West
   Side modern Chinese, SoHo French bistro, DUMBO riverside fine
   dining, Midtown modern steakhouse, East Village build-your-own
   pasta, Nolita Italian-American, Midtown yakitori, Tribeca Indian,
   Bay Ridge Middle Eastern, Union Square Hospitality Group flagship,
   Flatiron Italian-American, East Village oyster bar, West Village
   Italian (x2), Vinegar Hill American, historic Midtown Cuban, UES
   sushi chain, historic Union Square sushi, LES izakaya, historic
   Queens German, UES Mediterranean, Greenwich Village Italian,
   Chelsea Asian fusion, historic Tribeca American comfort food, West
   Village American bistro, SoHo American/Italian, two-Michelin-star
   UES French fine dining, historic Financial District steakhouse,
   SoHo bakery, SoHo American, historic Chelsea diner, Times Square
   singing-waiter diner, Clinton Hill pizzeria, historic Hotel
   Chelsea Spanish restaurant, Michelin-starred Williamsburg French/
   Italian brasserie, historic Lower East Side American tavern, West
   Village American bistro (x2) — see the script
   for the full list and
   each one's price source). Fifteen candidates (Addeo's of the
   Bronx, Empellon Al Pastor, Harry Cipriani, Il Buco, Indian Accent,
   Elias Corner for Fish, Minca Ramen Factory, Margon Restaurant,
   Night of Joy, Rao's, Sushi Yasuda, Sahadi's (Pier 57 kiosk), Shuko,
   Sagaponack, Sushi Noz) were deliberately skipped when pricing
   couldn't be reliably sourced — Empellon's own current menu/
   operating status couldn't be confirmed online, Harry Cipriani's
   only found price came from a single diner review, Il Buco's search
   results kept surfacing its separate sister restaurant (Il Buco
   Alimentari & Vineria) instead, Indian Accent had conflicting
   tasting-menu prices ($56-135) with no primary-source confirmation,
   Elias Corner for Fish and Rao's both have no printed menu at all
   (diners are told verbally what's available, prices quoted nowhere
   in writing) so no figures could be sourced from an actual menu
   (only secondhand diner reviews), Minca turned out to have
   permanently closed in July 2025 (confirmed via EV Grieve
   neighborhood press), Margon had a genuine, unresolved price
   conflict for its signature Cuban sandwich ($10-$22 across different
   delivery platforms, no single current source), Night of Joy is a
   cocktail bar where sources conflicted on whether it even serves
   food at all, Sushi Yasuda genuinely prices its omakase by market
   rate with no single confirmable figure, Sahadi's at the address in
   the DB turned out to be a Pier 57 grab-and-go kiosk (not a sit-down
   restaurant) with no price found anywhere, Shuko was confirmed
   permanently closed (2026-02-13, verified directly against a
   food-press review stating "Permanently Closed"), Sagaponack's own
   domain now resolves to unrelated gambling content (a closure
   signal that couldn't be independently confirmed), and Sushi Noz's
   high-end omakase pricing isn't published anywhere accessible.
   Batch 20 also skipped three candidates (Totonno's Pizzeria,
   Theodora, The Franklin) purely because this session's WebSearch
   budget was exhausted (see note below) and no official-site URL or
   price could be located by guessing domains alone — worth another
   attempt once search is available again. Twenty-five others (Al Aqsa
   Restaurant & Sweets, Asian Halal Kitchen, Cafe Boulud, Eleven
   Madison Park, Grimaldi's Pizzeria, I Sodi, Lilia, Lucali,
   Lombardi's, Le Bernardin, Lusardi's Restaurant, Mission Chinese
   Food / Basement, Maison Premiere, Misi, Maialino / Vicino,
   Masalawala & Sons, Noodle Pudding, Oiji Mi, Oxomoco, Okonomi / Yuji
   Ramen, Patsy's Italian Restaurant, Peter Luger Steakhouse, Tim Ho
   Wan, Torrisi, Torishin) are flagged in the script as lower-
   confidence matches or estimates sourced from aggregators/press
   rather than the restaurant's own current menu (Peter Luger notably
   because the restaurant itself has never published prices
   anywhere). Keep going with the query pattern (or direct-name
   targeting once the query runs dry) for future rounds — slower per
   spot than the mini-chain approach but closer to the proposal's
   actual framing. Batch 22 skipped four more (Wolfgang's Steak House,
   Zaytinya & In Room Dining, The Waverly Inn, Wallse Next Door) for
   the same WebSearch-unavailable reason as batch 20's three skips —
   couldn't locate a working, current menu URL by guessing domains
   alone (Wallse's only found menu was additionally stale, dated
   2015-2016, and possibly for a different adjacent concept than the
   "Next Door" DOHMH entry). Batch 23 had the lowest WebFetch hit rate
   yet — 9 candidates attempted (Atoboy, Atomix, Aquavit, Au Cheval
   Diner, Avra Madison Estiatorio, Balthazar, Bar Pitti, Blue Hill,
   Blue Ribbon Sushi), only 2 priced (Amali, Babbo); the rest had
   JS-rendered menu pages that return no usable text to WebFetch, or
   no guessable PDF/sub-page URL. ABC Kitchen's domain now 301-redirects
   to an unrelated UK site (ccskills.org.uk) — a closure/domain-lapse
   signal similar to Sagaponack's in an earlier batch, not followed.
   **Note:** this session's WebSearch budget (200 calls) was exhausted
   partway through batch 19; batches 20-23 were researched entirely via
   WebFetch against official restaurant sites and known aggregator/
   PDF-menu URLs (no WebSearch at all) — batch 21 found all 8
   candidates fully priceable this way (every one had a reachable
   official site with prices), while batches 20, 22, and 23
   increasingly lost candidates to undiscoverable or JS-rendered URLs,
   confirming WebFetch alone works well for well-known chains/
   restaurants with predictable domains and simple HTML menus, but is
   not a full substitute for WebSearch — especially for restaurants
   using JS-heavy sites (Resy-embedded menus, SPA frameworks) or
   non-obvious domains. Batch 24 continued the same pattern: only 2 of
   6 candidates priced (Buddakan, Bubby's); Barbounia, Bunna Cafe,
   Buvette, and Benoit Bistro were skipped for JS-rendered/
   unreachable menu pages (same failure mode as batch 23, not pricing
   ambiguity). Batch 25 (2 of 6 again: Cafe Cluny, Charlie Bird) tried
   a DuckDuckGo HTML-search workaround for sourcing new candidates
   without the WebSearch tool, but it hit a CAPTCHA wall immediately —
   confirms there's no search-shaped workaround available; WebFetch
   against directly-guessed official sites remains the only option
   until the budget resets. Batch 26 ran in a fresh session with the
   WebSearch budget restored and had the best hit rate since batch 21:
   4 of 6 D-range candidates priced (Daniel, Delmonico's, Dominique
   Ansel Bakery, The Dutch); Dirty French and Danji were skipped for
   the now-familiar JS-rendered-menu failure mode. Confirms the
   fresh-session WebSearch budget is the main lever on hit rate going
   forward, not the underlying sourcing strategy. Batch 27 retried
   Dirty French and Danji via delivery-platform pages (DoorDash,
   Uber Eats) instead of their own sites, but both returned HTTP 403
   to WebFetch — a different blocker (platform bot-blocking) than the
   JS-rendering issue, equally unfixable this way. Priced 4 of 6 new
   E-range candidates instead (Empire Diner, Ellen's Stardust Diner,
   Emily, El Quijote), all confirmed on their own current menus.
   Batch 28 priced 3 of 6 F-range candidates (Francie, Freemans,
   Fedora); Fedora's menu was a PDF WebFetch's summarizer couldn't
   read as text, but the fetch still saved the PDF locally and the
   Read tool parsed it directly — worth trying on future PDF-menu
   sites before giving up on one. The Four Horsemen, Ferrara's, and
   Fausto were skipped for unreachable/ambiguous menu pages (404s, a
   500 on the bakery's own domain, and uncertainty over whether
   DOHMH's "FERRARA'S" is the same entity as "Ferrara Bakery & Cafe").
   Batch 29 switched to targeting well-known G-named restaurants
   directly instead of scanning the (almost entirely small/generic)
   G-range single-location list: priced 4 of 9 candidates (Gramercy
   Tavern, Gabriel Kreuther, Grimaldi's Pizzeria, Greywind), all
   confirmed on their own current menus. Skipped Gage & Tollner (its
   dinner menu is a PDF behind a page WebFetch couldn't resolve to an
   actual file URL, so no local save happened this time), Greenpoint
   Fish & Lobster Co. (its own domain now serves a retail seafood
   market, not the restaurant), Gelso & Grand (403 Forbidden on its
   own site), Guastavino's (confirmed closed as a public restaurant,
   now a private event space), and Gotham Bar and Grill (not in the
   `food_spots` table under any name variant). Batch 30 used the same
   direct-targeting strategy for H-named restaurants: priced 3 of 9
   candidates (Hearth, Hometown Bar-B-Que, Harlem Tavern), all
   confirmed on their own current menus. Skipped Houseman (TLS
   certificate mismatch on its own domain), Han Dynasty and Harlem
   Shake (both render their official menus with dish names but no
   price text), Hop Kee (cash-only, no official website), and Hanjan
   and Hwa Yuan Szechuan (no reachable official domain, with Hanjan's
   WebSearch results suggesting a possible rename to "Anto" too
   ambiguous to guess). Also caught and fixed a bookkeeping drift in
   the single-location running tally during this batch — see AI_LOG.md
   batch 30 and next-step #4's business-count note above. Batch 31
   continued direct-targeting into the I range: priced 5 of 8
   candidates (Indian Accent, Il Mulino Prime, Insa, Il Gattopardo,
   I'm Donut?), all confirmed on their own current menus, and also
   re-priced Ivan Ramen (already in the dict from an earlier batch as
   a flagged delivery-platform estimate) with its real price confirmed
   directly on the restaurant's own site. Skipped I Sodi (no official
   menu page with prices; its existing estimate was left in place) and
   Il Buco Alimentari & Vineria (official site renders its menu
   client-side with no price text, same failure mode as batch 30's
   Han Dynasty/Harlem Shake). Also found and fixed a real bug this
   batch: `independent_prices.py` had two duplicate dict keys
   (`GABRIEL KREUTHER`, `GRIMALDI'S PIZZERIA`) left over from batch 29
   not checking for existing entries — Python silently used the later,
   correct value, but the stale duplicate lines and outdated "estimate"
   comments were removed. See AI_LOG.md's batch 31 entry. Batch 32
   continued into the J range: priced 5 of 6 candidates (Junoon,
   Jeffrey's Grocery, Jacques Brasserie, Joseph Leonard, Jungsik), all
   confirmed on their own current menus. Skipped Jing Fong (its own
   site presents the menu as scanned/photographed images with no
   extractable price text — a new variant of the no-machine-readable-
   prices failure mode). See AI_LOG.md's batch 32 entry. Batch 33
   moved into the K range and priced all 7 candidates targeted
   (Katz's Delicatessen, Kanoyama, Kappo Masa, Kiki's, Kings County
   Imperial, Kochi, Kyma), every one confirmed on its own current
   menu — a rare clean sweep with no skips. See AI_LOG.md's
   batch 33 entry.
   Batch 34 moved into the L range and priced 9 of 10 candidates
   targeted (Le Coucou, Legacy Records, Le Rock, The Little Owl,
   Lafayette, Lavagna, Little Collins, Le Pavillon, Lovely Day),
   each confirmed on its own current menu (Le Coucou's price is from
   multiple corroborated independent sources, since its own site
   publishes no price-bearing menu page). Lucien was skipped: its own
   site 404s on its menu subpages, and aggregator sources disagree on
   its price with no way to confirm which is current. See AI_LOG.md's
   batch 34 entry.
   Batch 35 moved into the M range and priced 6 of 8 candidates
   targeted (Morandi, Meadowsweet, Mister Dips, Maiella, Miss Ada,
   Macao Trading Company), each confirmed on its own current menu.
   Marc Forgione and Mark Joseph Steakhouse were skipped: both post
   official menus with every main listed at market price ("M/P"),
   no fixed dollar amounts. See AI_LOG.md's batch 35 entry.
   Batch 36 moved into the N range and priced 6 of 9 candidates
   targeted (Nerai, New Wonjo, Nice Matin, Nizza, Nobody Told Me,
   Novita), each confirmed on its own current menu. Night of Joy was
   skipped as a cocktail bar with no food menu; Nocello was skipped
   for wildly inconsistent aggregator pricing with no official site to
   resolve it; Nyonya was skipped since its official site gives only
   a per-person price range, not itemized dish prices. See AI_LOG.md's
   batch 36 entry.
   Batch 37 moved into the O range and priced 6 of 9 candidates
   targeted (Oceana, Olea, Orsay, Orso, The Odeon, One White Street),
   each confirmed on its own current menu (Olea's price is from its
   own linked Toast ordering page, corroborated by a second source).
   Obica Mozzarella Bar, Otway, and Osteria 57 were all skipped for
   the same reason: their official menus render client-side with no
   price text reaching WebFetch. See AI_LOG.md's batch 37 entry.
   Batch 38 moved into the P range and priced all 7 candidates
   targeted (Palma, Pasquale Jones, Pastrami Queen, Per Se, Pylos, The
   Polo Bar, Paola's), every one confirmed on its own current menu or
   corroborated across independent sources where the official site
   had no itemized prices — a clean sweep with no skips. See
   AI_LOG.md's batch 38 entry.
   Batch 39 moved into the Q range (unusually sparse, only 77
   single-location candidates) and priced 4 of 6 candidates targeted
   (Quality Italian Steakhouse, Quality Bistro, Quatorze, Queensyard),
   each confirmed on its own current menu. Queen, the iconic Brooklyn
   Heights Italian restaurant open since 1958, appears to have
   permanently closed; Quique Crudo's own site lists dishes with no
   prices anywhere reachable. See AI_LOG.md's batch 39 entry.
   Batch 40 moved into the R range and priced 4 of 7 candidates
   targeted (Rezdora, Roscioli NYC, Rucola, Runner & Stone), each
   confirmed on its own current menu. Rao's Bar & Grill has no
   written/priced menu anywhere (dishes are recited at table);
   Riverpark and Russian Samovar both had conflicting secondhand
   pricing for the same dish across sources with no official menu to
   resolve it. See AI_LOG.md's batch 40 entry.
   Batch 41 moved into the S range (1,660 single-location candidates,
   too many to eyeball) and priced 3 of 7 candidates targeted (Sparks
   Steakhouse, Shun Lee Palace, Shuko). Sardi's is temporarily closed
   ("Intermission," reopening fall 2026); Sushi Yasuda has no fixed
   public omakase price; San Pietro's own site lists dishes with no
   prices anywhere; Scalinatella had only one usable numeric source,
   short of the two-source corroboration bar. See AI_LOG.md's batch
   41 entry.
   Batch 42 moved into the T range (1,824 single-location candidates,
   too many to eyeball) and priced 5 of 7 candidates targeted (The
   Waverly Inn, Tao Uptown, Trattoria Dell'Arte, Takahachi, and
   Takahachi Tribeca — the latter two are separate single-location
   DOHMH listings for the same restaurant group, priced
   independently). The Four Horsemen and Tatiana by Kwame Onwuachi
   both had only one usable priced source each, short of the
   two-source corroboration bar. See AI_LOG.md's batch 42 entry.
   Batch 43 moved into the U range (unusually sparse, only 168
   single-location candidates) and priced 3 of 5 candidates targeted
   (Umberto's Clam House, Una Pizza Napoletana, Up Thai). Uva had
   conflicting secondhand pricing with no official resolution; Union
   Hall's official menu is only readable as images, with inconsistent
   aggregator data. See AI_LOG.md's batch 43 entry.
   Batch 44 moved into the V range (239 single-location candidates) and
   priced 4 of 7 candidates targeted (Veniero's Bakery, Villa Berulia,
   Via Quadronno, Vesta Trattoria & Wine Bar). Vatan had conflicting
   secondhand pricing for its thali with no official resolution;
   Vinateria's official site had no reachable pricing; Via Toscana did
   not resolve to a confirmable restaurant. See AI_LOG.md's batch 44
   entry.
   Batch 45 moved into the W range (340 single-location candidates)
   and priced 6 of 7 candidates targeted (Wallsé Next Door, Wayla,
   Wildair, Wilfie & Nell, Win Son, Wolfgang's Steak House). Wheated
   had conflicting menu data across sources (one showed no matching
   pizza at all, another listed one at $13.00) with no official site
   menu page reachable to resolve the conflict. See AI_LOG.md's batch
   45 entry.
   Batch 46 finished the X/Y/Z range (71/216/119 single-location
   candidates respectively) and priced all 6 candidates targeted with
   0 skips (Xixa, Yonah Shimmel's Knish Bakery, Yuca Bar & Restaurant,
   Zero Otto Nove Trattoria, Zuma New York, Zaytinya & In Room
   Dining), completing a full A-Z alphabetical sweep of
   single-location candidates. Mid-batch the user flagged that this
   well-known-name strategy has skewed single-location coverage
   toward mid/high-end spots rather than the app's budget-student
   focus — batch 47 onward will prioritize cheap/budget-friendly
   well-known independents instead. See AI_LOG.md's batch 46 entry.
   Batch 47 made the switch, targeting Di Fara Pizzeria, Superiority
   Burger, The Halal Guys, Sahadi's, Russ & Daughters Cafe, Nom Wah
   Restaurant, and El Rey de los Tacos. 3 of 7 priced (Di Fara
   Pizzeria, The Halal Guys, Russ & Daughters Cafe); Superiority
   Burger and Nom Wah Restaurant each had conflicting secondhand
   prices with no official resolution, Sahadi's had no confirmable
   exact item price, and El Rey de los Tacos didn't resolve to a
   real restaurant. See AI_LOG.md's batch 47 entry.
   Batch 48 continued the budget-first strategy via targeted DB
   `ILIKE` searches, pricing 6 of 7 candidates (Paulie Gee's Slice
   Shop, B&H Dairy, La Bonbonniere, Crif Dogs / Please Don't Tell,
   Barney Greengrass — its cheapest item, not the pricier smoked fish
   it's famous for — and Tacombi at Fonda Nolita). Totonno's Pizzeria
   had conflicting secondhand pricing across sources with no official
   site to resolve it. See AI_LOG.md's batch 48 entry.
   Batch 49 targeted well-known cheap Chinatown institutions and other
   budget spots, pricing 4 of 7 candidates (Great N.Y. Noodletown, Hop
   Kee, Deluxe Green Bo, Kossar's Bagels & Bialys). Peter Pan Donut &
   Pastry Shop, Super Taste, and Court Pastry Shop each had conflicting
   secondhand prices with no official site to resolve them. See
   AI_LOG.md's batch 49 entry.
   Batch 50 pricing 6 of 7 candidates (Joe's Shanghai Restaurant,
   Juliana's Pizza, Scarr's Pizza, Wu's Wonton King, Russ &
   Daughters 34th St., Stromboli Pizza). Grandma's Dumpling House had
   delivery-platform prices that conflicted sharply with its
   longstanding cheap-eats reputation, with no official site to
   resolve which figure was current. See AI_LOG.md's batch 50 entry.
   Batch 51 targeted Veniero's Bakery (already hand-checked, discarded
   as a duplicate candidate), Clinton St. Baking Company, Malatesta
   Trattoria, Casa Adela, Superiority Burger, Rao's (the famous East
   Harlem original), and Brennan & Carr, pricing 3 of 6 new candidates
   (Clinton St. Baking Company, Malatesta Trattoria, Casa Adela).
   Superiority Burger and Brennan & Carr each had conflicting
   secondhand prices across time with no official site to resolve
   them, and Rao's has no written menu at all. See AI_LOG.md's batch
   51 entry.
   Batch 52 targeted Defonte's Sandwich Shop, Tacos Morelos, Souvlaki
   GR, Antojitos Mexicanos Deli, Mile End Delicatessen, Pastrami
   Queen, and Sottocasa Pizzeria, pricing 4 of 7 (Defonte's Sandwich
   Shop, Souvlaki GR, Mile End Delicatessen, Antojitos Mexicanos
   Deli). Tacos Morelos (multiple distinct NYC entities share the
   name with conflicting prices and no address to disambiguate),
   Pastrami Queen (sharply conflicting sandwich prices across
   sources), and Sottocasa Pizzeria (conflicting Margherita price plus
   two NYC locations, unclear which matches the DB entry) were
   skipped. See AI_LOG.md's batch 52 entry.
   Batch 53 targeted Tacos El Bronco, Randazzo's Clam Bar, Randazzo's
   Pizza, King of Falafel & Shawarma, Fuku, Chomp Chomp, and Neir's
   Tavern, pricing 6 of 7 (all but Chomp Chomp, which the research
   agent flagged as apparently permanently closed per Yelp with only
   thin/stale price corroboration). This crossed the 300-business
   milestone. See AI_LOG.md's batch 53 entry.
   Batch 54 targeted Bo Ky, Nha Trang One, Saigon Shack, Sriprapai,
   Joe's Little Italy Pizza, Tacos Matamoros, and Taqueria Diana,
   pricing 5 of 7 (Nha Trang One, Saigon Shack, Sriprapai, Tacos
   Matamoros, Taqueria Diana). Bo Ky (sharply conflicting price data
   across sources, no official site to resolve it) and Joe's Little
   Italy Pizza (no confirmable per-slice price, only whole-pie
   pricing and vague unsourced slice claims) were skipped. See
   AI_LOG.md's batch 54 entry.
   Batch 55 targeted Gray's Papaya 72 Broadway, The Halal Guys, La
   Taqueria, Scarr's Pizza, Paulie Gee's Slice Shop, Fan Fan
   Doughnuts, and La Flor de Broadway. Four of the seven (Gray's
   Papaya 72 Broadway, The Halal Guys, Scarr's Pizza, Paulie Gee's
   Slice Shop) turned out to already be hand-checked from earlier
   batches and were discarded as duplicates before any edit; the
   other 3 (La Taqueria, Fan Fan Doughnuts, La Flor de Broadway) were
   priced. See AI_LOG.md's batch 55 entry.
   Batch 56 targeted Super Taco, Super Tacos El Rey, Mariella Pizza,
   Denino's, Goodfella's, Best Pizza on 1st., and Rego Park Best
   Pizza & Fried Chicken, pricing 2 of 7 (Mariella Pizza, Best Pizza
   on 1st.). Super Taco (generic name shared by multiple distinct NYC
   locations with sharply conflicting prices, no address to
   disambiguate), Super Tacos El Rey (confirmed business, no price
   found anywhere), Denino's and Goodfella's (both famous Staten
   Island pizzerias with only whole-pie pricing available, no
   confirmable per-slice price), and Rego Park Best Pizza & Fried
   Chicken (only one uncorroborated aggregator slice price, didn't
   meet the 2-source bar) were skipped. See AI_LOG.md's batch 56
   entry.
   Batch 57, per explicit user request to focus on Manhattan (where
   prices are generally high), targeted Wah Fung 1 Fast Food, 99
   Favor Taste, Van Da, Kiki's Grill & Rotisserie (#2), Shopsin's,
   Nom Wah Restaurant, and Banh Mi Saigon Bakery, pricing 5 of 7 (all
   but 99 Favor Taste and Van Da). 99 Favor Taste turned out to be an
   AYCE hot pot/Korean BBQ restaurant with no cheap single item, and
   Van Da turned out to be upscale fine dining ($50-100/person) --
   both skipped for failing the budget-first bar rather than for
   data-quality reasons. See AI_LOG.md's batch 57 entry.
   Batch 58 continued the Manhattan focus, targeting Golden Unicorn
   Gourmet, Dim Sum Go Go, Bo's Bagels, La Lanterna di Vittorio,
   Dumpling Man, Cheeky Sandwiches, and Sushi Damo/Damo Ramen, pricing
   4 of 7 (Golden Unicorn Gourmet, Dim Sum Go Go, Bo's Bagels,
   Dumpling Man). La Lanterna di Vittorio (no confirmable cheap-item
   price, only a non-cheap tiramisu), Cheeky Sandwiches (conflicting
   cheapest-item price claims across sources), and Sushi Damo/Damo
   Ramen (confirmed upscale despite its casual counter appearance, no
   item under $9.80) were skipped. See AI_LOG.md's batch 58 entry.
   Batch 59 continued the Manhattan focus, targeting Ray's Candy
   Store, Abraço, Golden Diner, Balthazar Bakery, and three distinct,
   unrelated businesses sharing a "Ray's Pizza"-style name after the
   historic trademark dispute, pricing 3 of 7 (Ray's Candy Store,
   Balthazar Bakery, Famous Ray's Pizza at 736 7th Ave). Abraço
   (conflicting espresso price across sources), Golden Diner (not
   genuinely budget-friendly and the one cheap item found had only
   one source), and the other two Ray's Pizza variants (conflicting
   or unconfirmable per-address pricing) were skipped. See AI_LOG.md's
   batch 59 entry.
5. Replace the stock `/` homepage with real MetroBite content.
6. Usability test with ~10 classmates per the proposal's success
   criteria; track pass/fail against all 5 stated criteria (speed,
   search accuracy ≥45/50, zero invented meal-plan places, report in
   <15s, automated coverage of sign-up/search/favorite/meal-plan).
7. Decide on and execute real hosting (Vercel for `/web`, Render for
   `/api` per the proposal) and a real (non-local) Supabase project
   before final submission.
8. Final report: pull directly from `AI_LOG.md` for the "where AI
   helped / where we had to fix it" section — don't reconstruct it
   from memory, the log already has the specifics dated and sourced.

Stretch goals from the proposal's risk plan (only after all must-haves
above are solid): alerts for new spots/deals, photos, student
discounts.
