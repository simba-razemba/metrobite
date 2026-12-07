# Evaluation evidence

Every number we quote, how it was produced, and how to reproduce it.
Latest green CI run on GitHub: [47916048431](https://github.com/simba-razemba/metrobite/actions/runs/47916048431) (2026-12-07): 129 API tests, 0 skipped; 46 guard tests; 0 secrets in 150 files.
checks run in CI on every push; paid or manual ones are run on purpose and
recorded in `AI_LOG.md`.

## Summary

| What | Result | Date | How to reproduce | Runs in CI? |
| --- | --- | --- | --- | --- |
| AI search accuracy (target ≥ 45/50) | **39/50 → 50/50 → 49/50** | 2026-11-30, 2026-12-01 | `cd api && uv run python -m app.evals.search_accuracy` (needs `ANTHROPIC_API_KEY`, paid) | No: paid; manual gate with the `search-eval` skill |
| API tests, with a database | **133 passed, 0 skipped** | 2026-12-08 | See "API tests" below | Yes |
| API tests, no database | 93 passed, 40 skipped | 2026-12-08 | `cd api && uv run pytest -q` | (subset of the above) |
| Guardrail hook tests | **46 passed** | 2026-12-07 | `cd api && uv run pytest -q ../.claude/hooks` | Yes |
| Secret scan of every tracked file | **0 found** (a planted fake key is caught) | 2026-12-07 | `python3 .github/ci/scan_secrets.py` | Yes |
| Web lint, types, production build | pass | 2026-12-07 | `cd web && pnpm lint && pnpm exec next typegen && pnpm exec tsc --noEmit && pnpm build` | Yes |
| End-to-end browser tests (Playwright) | **13/13** | 2026-12-01 | `HANDOFF.md`, "Still to do" item 2 (needs Docker + local Supabase) | No: needs the full Supabase stack |
| Live site check | all pages 200; API warm 0.3 s; AI parse 2.5 s; meal plan 5 s | 2026-12-01 | `curl https://metrobite-api.onrender.com/health` and the pages; `AI_LOG.md` 2026-12-01 | No |
| Price plausibility | 233 one-item prices (< $4) found; 240 spots set back to unknown | 2026-12-01 | `cd api && uv run python -m app.seed.independent_prices` (prints the counts) | Unit + DB tests yes |
| Usability test (~10 students) | **Not run** before the presentation; see "Success criteria" below | — | Test plan doc | No |

## Success criteria: what is shown, and what is not

The proposal set five criteria. The usability test with 10 classmates did
not happen before the presentation, so the two criteria that need a person
timing a task are **not measured**. We report that rather than estimate it.

| Criterion | Status | Evidence |
| --- | --- | --- |
| Speed: spots under $10 in under 30 s | **Not measured with students** | The system side is fast: warm API 0.3 s, AI parse 2.5 s (live check, 2026-12-01). How long a student takes was never timed |
| Search accuracy: 45 of 50 requests | **Met: 49/50** | `api/research/search_accuracy_2026-12-01.csv` |
| No made-up places in meal plans | **Met by design, tested** | Spot ids not among the database candidates are dropped (`api/app/mealplan/draft.py`); `test_hallucinated_spot_id_is_dropped`, `test_pick_for_unrequested_day_is_dropped`, fallback tests in `test_assemble.py` |
| Reporting: flag in under 15 s, flagged spots leave search | **Half met** | Hiding is tested end to end: `api/tests/moderation/test_auto_hide.py` (2 students hide a spot; 1 student twice, or other report types, don't; a restore brings it back). The test fails when the database rule is removed. The 15-second time was never measured |
| Testing: automated tests + 10-person usability test | **Half met** | Automated: 13/13 e2e (sign-up, search, favorite, meal plan, reports), 133 API tests in CI. Usability test: not run |

The search eval also still lacks its planned check on fresh phrasings from
students; its 49/50 is on requests the prompt was tuned against.

## AI search accuracy: the 50-request eval

- **What it measures:** the proposal's success criterion. The assistant must turn at least 45 of 50 plain-English
  requests into the right filters.
- **Test set:** `api/evals/search_cases.json`. It covers stations named many ways, price formats ("ten bucks",
  "$7.50"), cuisines, dietary needs, combinations, requests with no station, and timing ("open now", "late").
- **Scorer:** `api/app/evals/search_accuracy.py`. It is strict: a filter the student didn't ask for fails the case,
  because it would narrow the real search. The scorer has its own tests, which run free in CI:
  `api/tests/test_search_accuracy_eval.py`.
- **History, from `AI_LOG.md`:**
  1. **39/50 (78%).** Not met. Our prompt listed "vegan" and "halal" as *cuisines*, so dishes were dropped. Three
     failures were the scorer's fault: "23rd St" didn't match "23". We fixed the prompt and the scorer, with a test.
     No expected answer was changed.
  2. **50/50.** Met.
  3. **49/50** after adding open now / open late. The miss: for "nut-free snacks" the model set food to "snacks",
     which is a reasonable reading. We left it rather than tune to one case.
- **Caveat:** the prompt was tuned on these same 50 requests, so the score is an upper bound for new phrasings.
  The usability test logs fresh requests from students to check this.
- **Raw output:** [`api/research/search_accuracy_2026-12-01.csv`](../api/research/search_accuracy_2026-12-01.csv),
  one row per request with the filters the model returned and why a case failed.
  It shows 49 of 50 passed; the one failure is `nut-free snacks`
  (`food: unexpected 'snacks'`). Only this run's file is in the repo.

## API tests

Unit tests run anywhere. The 40 database tests run against a real Postgres
and are skipped unless `DATABASE_URL` is set. Until 2026-12-07 they only ran
on a developer's local Supabase. CI now builds the schema from scratch on
every push:

1. `.github/ci/supabase_stubs.sql` creates the roles and the `auth` schema
   that Supabase provides, so the migrations run on plain Postgres.
2. Every file in `supabase/migrations/` is applied in order. This proves the
   migrations still build a working database from zero.
3. `.github/ci/fixture_seed.sql` adds a small data set: the real MTA
   stations the tests look up, and 22 made-up spots (priced, unpriced,
   estimated, halal, vegan, always open, never open). This replaces
   downloading ~140k rows from NYC Open Data.
4. `pytest -rs` runs, and the job **fails if any test was skipped**, so
   "passing" can't quietly mean "didn't run".

To reproduce locally against a throwaway database (never the live one):

```bash
createdb ci
psql -d ci -v ON_ERROR_STOP=1 -f .github/ci/supabase_stubs.sql
for f in supabase/migrations/*.sql; do psql -d ci -v ON_ERROR_STOP=1 -f "$f"; done
psql -d ci -v ON_ERROR_STOP=1 -f .github/ci/fixture_seed.sql
cd api && DATABASE_URL=postgresql:///ci uv run pytest -q -rs
```

**What this found:** when the database tests first ran in this setup, two of
them failed. They expected a budget search to return only spots with a known
price. That was true before 2026-11-18, when cuisine estimates began counting
toward a budget (on purpose, labelled "est."). The tests had never been
updated because nothing ran them routinely. We fixed the tests, not the code:
the intended rule already has its own test
(`test_unpriced_spots_get_cuisine_estimate_and_count_toward_budget`). We also
corrected the out-of-date docstring in `search_near_station`.

## Guardrail hooks

`.claude/hooks/test_guard.py` checks both directions, for 46 cases:

- **Blocked:** editing, appending to or deleting a committed migration;
  reading or editing `.env`, `.env.local` or `.env.production`; `cat` or
  `grep` of env files; pushing to master or main (including `HEAD:master`);
  `--force` and `-f`;
  writing a real Anthropic, Brevo or Supabase secret key, or a remote
  database password, into a file or a command.
- **Allowed:** new migrations, reading migrations, running migrations into a
  database, `.env.example`, feature-branch pushes, `--force-with-lease`.
- It also runs the hook as Claude Code does (JSON on stdin) to check the
  exit code and the message.

`after_edit.py` was checked by hand three ways:

- A clean API edit: exit 0.
- A web file: skipped, exit 0.
- A deliberately broken API file: exit 2, with the failing test shown. The
  file was then restored.

## What is *not* verified automatically

- AI quality on new phrasings: the eval is manual and paid, and is tuned on
  its own cases.
- Browser flows: the Playwright suite runs locally only.
- The live deployment: checked by hand on 2026-12-01; UptimeRobot pings
  `/health` every 5 minutes.
- The Supabase MCP connection: configured, but its first use needs a person
  to sign in, so it hasn't been exercised in CI.
- The guard reads commands as text: it can't tell a heredoc's prose from
  a real command, so a line that names both a reader like `grep` and an
  env file is blocked even when nothing reads one. We accept that false
  positive (put such text in a file); it fails safe.
- How fast students complete tasks, and what confuses them: the usability
  test was not run.
- Researched prices: range-checked as a whole list (no meal under $4), but
  each value is not checked against a menu.
