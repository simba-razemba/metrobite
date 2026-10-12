# AI Log

Running log of prompts used with AI coding tools (Claude Code, GitHub Copilot) during MetroBite development: what we asked, what came back, and what we had to fix. Newest entries at the top.

## 2026-10-12 — Data model, local Supabase, seed pipeline

- **Who:** Simbarashe, via Claude Code
- **Prompt:** Design and validate the weeks 1-3 deliverables: the Postgres schema/RLS policies, and a seed pipeline pulling from the MTA stations and DOHMH restaurant inspection NYC Open Data sources, run end-to-end against a real local Supabase instance (not just written and assumed correct).
- **Outcome:** Mostly worked first-try, but validating against live data and a live DB surfaced real problems a quick glance at the proposal's data model wouldn't have caught:
  - The proposal's data model put "distance from the station" directly on `food_spots`. That's wrong once you think about it — a spot is near several stations, each at a different distance — so distance became a `spot_station_distances` join table instead. Documented as a deliberate refinement in `docs/DATA_MODEL.md` rather than silently diverging from the written proposal.
  - DOHMH's dataset has no price field at all, and one row per violation per inspection (not one per restaurant), so the seed script has to dedupe to the most recent graded inspection per `camis`. A few rows also carry `"0"`/`"0"` lat-lon sentinels or geocode errors outside NYC; both get filtered before insert, with unit tests covering each case.
  - Supabase's local stack failed to come up on the first `supabase start` — the bundled analytics (Logflare) container failed its own internal health check (`No Free Plan created yet in database`), unrelated to our schema, and it tore the whole stack down. Disabled `[analytics]` in `supabase/config.toml`, which isn't needed for local dev anyway.
  - `supabase gen types typescript --local > file.ts` with stdout+stderr both going to the file mixed CLI log lines into the generated TypeScript. Had to regenerate with stderr suppressed.
  - Separately, discovered `web/.env.example` had never actually been committed since the very first scaffolding session: create-next-app's generated `web/.gitignore` has a blanket `.env*` pattern that also swallows `.env.example`, and `git add` silently respects `.gitignore` for files never yet tracked. No error, no warning — it just wasn't there. Fixed with a `!.env.example` negation line. Worth remembering: a gitignore review (`git ls-files` for every "I added this" file) is cheap, and an AI assistant saying a file was "added" isn't the same as confirming it's actually in the repo.
- **Verified, not just assumed:** ran the real seed pipeline against a live local Postgres (496 stations, 27,032 restaurants, 248,687 spot-station links), confirmed RLS via the REST API with the anon key (public tables readable, `profiles` empty for an unauthenticated request), and ran both pytest and Playwright suites green before committing.

## 2026-10-09 — Repo scaffolding

- **Who:** Simbarashe, via Claude Code
- **Prompt:** Scaffold a standalone `metrobite` repo: Next.js + TypeScript + Tailwind + MapLibre + Recharts in `/web` (pnpm), FastAPI in `/api` (uv), smoke tests for both (Playwright, pytest), `.env.example` stubs for Supabase/Anthropic, `docs/PROPOSAL.md`, this log.
- **Outcome:** Worked well end-to-end. `create-next-app` and `uv init` did almost all of the boilerplate correctly on the first pass.
- **Had to fix:** `pnpm`'s global npm install was silently blocked by npm's `allowScripts` guard (no postinstall shim), which made the first `create-next-app` run fail with "pnpm is not recognized." Reinstalled pnpm with `--allow-scripts=pnpm` to fix. Also had to find `uv`'s install location manually — `pip install uv` put it under the Python user Scripts dir, which wasn't yet on the shell's `PATH`.
