# MetroBite — Handoff

## Project goal

NYC subway-station-based food finder for budget-conscious students (course project, "Effective Coding with AI"). Three core features per `docs/PROPOSAL.md`: plain-English search, a map, and a budget meal-plan assistant, all backed by real NYC Open Data (MTA stations + DOHMH inspections) plus a to-be-entered hand-checked price list. Timeline: weeks 1-3 data model/seed, 4-6 search/map/auth, 7-9 AI assistants (done), 10-12 polish/testing/report.

Repo: `C:\Users\simba\repos\metrobite`, pushed to `https://github.com/simba-razemba/metrobite` (private). Full prompt-by-prompt history in `AI_LOG.md` — read it before writing the final report.

## Stack & layout

- `/web` — Next.js 16 (TypeScript, Tailwind, MapLibre), pnpm. Supabase auth via `@supabase/ssr`.
- `/api` — FastAPI, uv. Calls Claude (`claude-opus-5`) for structured-output search parsing and meal-plan drafting.
- `/supabase` — local Supabase stack (Postgres, Auth, REST) via `supabase start`. Migration in `supabase/migrations/`.
- `/docs/DATA_MODEL.md` — schema rationale and deliberate refinements vs. the original proposal.

## Key decisions (see DATA_MODEL.md and AI_LOG.md for full reasoning)

- Distance is a `spot_station_distances` join table, not a `food_spots` column (a spot is near several stations).
- No PostGIS — plain lat/lon + Haversine, fine at ~496 stations.
- Price is nullable with a `price_source` enum (`hand_checked`/`community`/`unknown`); a budget filter excludes unknown-price spots rather than guessing.
- AI features are resilient, not hard dependencies: `/search/parse` has a manual "search without AI" fallback in the UI; `/meal-plan/draft` falls back to the already-ranked top candidate per day if the key is missing or the call fails.
- Meal-plan **drafting** is stateless, no auth needed (same shape as `/search/results`). **Saving** a plan goes straight from the browser to Supabase via RLS — the API never verifies a JWT.
- AI picks (search filters, meal-plan spots) are always validated against real DB data before being trusted; hallucinated ids are dropped silently.

## Current state (all pushed, all green)

- Schema: `profiles`, `subway_stations`, `food_spots`, `spot_station_distances`, `favorites`, `community_reports`, `meal_plans`/`meal_plan_entries`, full RLS.
- Seed pipeline (`api/app/seed/run.py`): 496 stations, 27,032 DOHMH restaurants, 248,687 spot-station links. Re-run with `uv run python -m app.seed.run` (needs `DATABASE_URL`).
- Search: `/search/parse` (LLM → filters) + `/search/results` (station resolve + rank by distance/price/grade/popularity), web page at `/search` with map.
- Auth: `/login`, `/signup`, session-aware header, profile row created on signup.
- Meal plan: `/meal-plan/draft` (API) + `/plan` page (7-day station form, draft/review/remove/save, overwrite-on-resave for the same week).
- Favorites: `FavoriteButton` (client-side straight to Supabase, no API route) on `/search` results + a `/favorites` "my spots" page. No API involvement, same draft/save split philosophy as meal plans.
- Tests: 41 pytest (`api/`), 11 Playwright (`web/e2e/`), all passing. `cd api && uv run pytest`; `cd web && pnpm exec playwright test` (needs both dev servers + local Supabase running).
- `AI_LOG.md` has one dated entry per work session — keep appending to it, it's a course deliverable.

## Open issues / known gaps

1. **Only chain spots have price data.** `api/app/seed/hand_checked_prices.py` backfilled 2,294/27,032 active spots (41 chain names, e.g. Dunkin', Starbucks, McDonald's) to `price_source='hand_checked'` using researched chain menu pricing — enough to demo budget filtering, but every independent (non-chain) spot is still `price_source='unknown'`. The proposal's ~300 hand-checked independent spots still haven't been entered; that's still manual data-entry work for the final report, not something to fabricate.
2. **`ANTHROPIC_API_KEY` is unset.** The AI code paths (structured-output parsing, meal-plan drafting) are only verified via their fallback logic, never against the real API. Get a key and smoke-test both before the final report.
3. **No community-reports UI yet** (favorites UI is done — see above), though the schema/RLS already support it (`community_reports` table, policies in place). Must-have per the proposal.
4. **Station-name matching is literal substring (`ILIKE`)**, not fuzzy — "Union Square" doesn't match the MTA's actual "14 St-Union Sq". The AI search parser is meant to bridge this for free-text search, but the `/plan` page's manual station inputs have no such help.
5. Dev environment gotcha (Windows): background dev servers/Docker sometimes survive across sessions and squat on ports 3000/8000. If a server won't start or `/health` acts stale, check `Get-NetTCPConnection -LocalPort <port>` / `Get-Process` before assuming a code bug.

## Next steps (weeks 10-12: polish, testing, docs, report)

1. Hand-check a batch of real *independent* (non-chain) spot prices — chain coverage is now handled by `hand_checked_prices.py`, but that script can't help with the independent spots the proposal's ~300-spot list was meant to cover.
2. Get a real `ANTHROPIC_API_KEY`, test both AI paths live, update `AI_LOG.md` with what worked / what needed prompt fixes.
3. ~~Build favorites (save/list spots, "my spots" page)~~ — done.
4. Build community reports (flag a closed/wrong spot, one tap from search results) — Muziwandile's area.
5. Usability test with ~10 classmates per the proposal's success criteria; track pass/fail against the 5 stated success criteria (speed, search accuracy, no made-up places, reporting speed, test coverage).
6. Decide on real hosting (Vercel + Render per proposal) and a real Supabase project before final submission — everything so far is local-only.
7. Final report: pull directly from `AI_LOG.md` for the "where AI helped / where we had to fix it" section.
