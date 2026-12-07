# MetroBite

Find cheap, real food near your subway stop. Tell it what you want in plain
English ("cheap halal near Union Square under ten bucks"), check the filters
it understood, and get spots near that station with walk times, prices and
whether they're open. Signed-in students can save favorites, plan a week of
lunches on a budget, submit prices, report closed spots and add new ones.

**Live:** https://metrobite-topaz.vercel.app (Manhattan only)

![CI](https://github.com/simba-razemba/metrobite/actions/workflows/ci.yml/badge.svg)

## Final-project deliverables

| Requirement | Where |
| --- | --- |
| System diagram | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): the app, and the AI workflow harness |
| Evaluation evidence | [`docs/EVALUATION.md`](docs/EVALUATION.md): every number, with the command that reproduces it |
| AI-use record | [`AI_LOG.md`](AI_LOG.md): prompts, what worked, what we had to fix, how it was verified (newest first) |
| Code walkthrough | [`docs/WALKTHROUGH.md`](docs/WALKTHROUGH.md): one search traced through the code, plus the harness |
| Code ownership | [`docs/OWNERSHIP.md`](docs/OWNERSHIP.md): who owns what, likely questions with answers, a two-minute harness demo |
| Planning before implementation | [`PLAN.md`](PLAN.md) (this phase), [`docs/PROPOSAL.md`](docs/PROPOSAL.md) (original plan), [`HANDOFF.md`](HANDOFF.md) (current state) |

## How we build it with AI (the harness)

| Piece | File | What it does |
| --- | --- | --- |
| Persistent instructions | [`CLAUDE.md`](CLAUDE.md) | 10 rules every agent session reads, each from a real incident in `AI_LOG.md` |
| Plan | [`PLAN.md`](PLAN.md) | Written before the work, ticked as it lands |
| Reusable skills | [`search-eval`](.claude/skills/search-eval/SKILL.md), [`new-migration`](.claude/skills/new-migration/SKILL.md) | Run, judge and record the 50-request AI search eval without editing expected answers; add a schema change safely (new file, RLS, throwaway-DB test, run on live Supabase before merge) |
| MCP / tool access | [`.mcp.json`](.mcp.json), [`.claude/settings.json`](.claude/settings.json) | Supabase MCP scoped to our project and **read-only**. Allow / ask / deny lists: tests allowed; SQL and the paid eval need asking; `.env` reads, pushes to master and database writes denied |
| Guardrail hook | [`.claude/hooks/guard.py`](.claude/hooks/guard.py) | Before each tool call, blocks editing applied migrations, touching `.env` files, writing real keys into files or commands, pushing to master and force-pushing. 46 tests |
| Verification hook | [`.claude/hooks/after_edit.py`](.claude/hooks/after_edit.py) | After an API edit, reruns the API tests and sends failures back to the agent |
| CI | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Every push: Postgres plus all migrations, then 133 API tests (fails if any are skipped), guard tests, a secret scan of every file, web lint, types and build |

## Layout

- `web/`: Next.js 16 front end (TypeScript, Tailwind, MapLibre), using pnpm.
  It's deployed on Vercel.
- `api/`: FastAPI (Python 3.12, uv). It handles AI search parsing, search,
  meal-plan drafting and moderation, and is deployed on Render.
- `supabase/migrations/`: the database schema (Postgres with row-level
  security), applied in filename order.
- `api/app/seed/`: loads MTA stations and DOHMH restaurants from NYC Open
  Data, and opening hours from OpenStreetMap.
- `api/evals/`: the 50-request search-accuracy test set.

## Run it locally

```bash
# API
cd api
cp .env.example .env        # then fill in values yourself; never commit .env
uv sync
uv run uvicorn app.main:app --reload
```

```bash
# Web
cd web
cp .env.example .env.local
pnpm install
pnpm dev
```

For a local database: `npx supabase start`, then `npx supabase migration up`,
then `cd api && uv run python -m app.seed.run`. See `HANDOFF.md` for the
details and the traps we hit.

## Verify it

```bash
cd api && uv run pytest -q                       # unit tests (DB tests skip without DATABASE_URL)
```

```bash
cd api && uv run pytest -q ../.claude/hooks      # guardrail tests
```

```bash
cd web && pnpm lint && pnpm exec next typegen && pnpm exec tsc --noEmit    # web checks
```

```bash
cd web && pnpm exec playwright test --trace off  # e2e: needs local Supabase, see HANDOFF.md
```

```bash
cd api && uv run python -m app.evals.search_accuracy   # paid: needs ANTHROPIC_API_KEY
```

To run the database tests the way CI does, against a throwaway Postgres, see
[`docs/EVALUATION.md`](docs/EVALUATION.md#api-tests).
