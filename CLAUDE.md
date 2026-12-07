# MetroBite — instructions for AI coding agents

MetroBite helps NYC students find cheap, real food near a subway station.
Live: https://metrobite-topaz.vercel.app. Read `HANDOFF.md` for the current
state and `PLAN.md` for work in progress. Every rule below comes from a real
incident recorded in `AI_LOG.md`.

## Layout

- `web/` — Next.js 16 app (pnpm). Read `web/AGENTS.md` first: this Next.js
  differs from your training data.
- `api/` — FastAPI service (uv, Python 3.12): search, meal plan, moderation.
- `supabase/migrations/` — the database schema, applied in filename order
  (to change it, use the `new-migration` skill).
- `api/evals/` — the 50-request search-accuracy eval (see the `search-eval` skill).

## Commands

```bash
cd api && uv run pytest -q                      # API tests (DB tests need DATABASE_URL)
cd api && uv run python -m app.evals.search_accuracy   # paid: needs ANTHROPIC_API_KEY
cd web && pnpm lint && pnpm exec next typegen && pnpm exec tsc --noEmit   # web checks
cd web && pnpm exec playwright test --trace off # e2e: needs local Supabase, see HANDOFF.md
```

## Rules

1. **Work on a branch, never push to `master`.** One branch per feature; a
   person reviews and merges. Never rewrite pushed history.
2. **Migrations are append-only.** Never edit a file in
   `supabase/migrations/` that is already committed: it may already be applied
   to the live database. Add a new, later-dated file instead. Every new
   migration must be run in the Supabase SQL editor *before* the code that
   needs it is merged; say so in your reply.
3. **Never read, print or commit secrets.** Don't open `.env` / `.env.*`
   files (only `.env.example`). Never echo a key, put one in a URL, a log, a
   test or the chat. A key that was pasted into a chat is exposed: tell the
   person to replace it.
4. **The AI suggests, the database decides.** Search results and meal-plan
   spots must come from database rows. Any spot id an AI returns is checked
   against the candidates we gave it (`api/app/mealplan/`); keep it that way.
5. **Show unknowns as unknown.** No invented prices, hours or places. An
   estimate is labelled as an estimate (grey, "est.").
6. **Never edit an expected answer in `api/evals/search_cases.json` to match
   what the model said.** Fix the prompt, or the scorer if it is provably
   wrong, and record which in `AI_LOG.md`.
7. **Verify what you claim.** "File added" means `git ls-files` shows it.
   "Tests pass" means you ran them and saw the output. "Works" means you ran
   it against the real system, not just read the code. Say what you did not
   check.
8. **Check data for plausibility, not just existence.** A researched value
   must answer the question asked (a *meal* price, not one item); range-check
   whole lists before trusting them.
9. **Tests must not touch the live site.** `web/.env.production.local`
   overrides `.env.local` for builds; move it aside before local e2e runs.
10. **Log the session.** Add an `AI_LOG.md` entry (newest first): who, the
    prompt, what worked, what had to be fixed, how it was verified.

## Guardrails that enforce this

`.claude/settings.json` runs `.claude/hooks/guard.py` before every edit and
shell command (rules 1–3) and `.claude/hooks/after_edit.py` after API edits
(reruns the fast tests). CI (`.github/workflows/ci.yml`) runs every test on
each push. Don't disable or work around them; if one blocks you wrongly, say
so and fix the hook with a test.
