# PLAN.md — AI-native workflow and mini harness (weeks 12–15)

Written before implementation, on 2026-12-07. Status is updated as each step
lands; the original product plan (weeks 1–12) is `docs/PROPOSAL.md`.

## Goal

Make the way we build MetroBite with AI explicit, controlled and checked by
machines, not only by us remembering to be careful. Every rule we learned
the hard way (see `AI_LOG.md`) should end up as one of:

- a **persistent instruction** the agent reads every session,
- a **reusable skill** for a task we repeat,
- **controlled tool access** (what the agent may and may not touch),
- a **hook or CI check** that blocks or catches the mistake automatically.

## Requirement → what we add

| Course requirement | Artifact | Why this one |
| --- | --- | --- |
| Persistent instructions | `CLAUDE.md` (root) | Project rules from `AI_LOG.md`: branches, migrations, secrets, verify claims |
| PLAN.md | this file | Planning before implementation, with status |
| Reusable skill | `.claude/skills/search-eval/SKILL.md` | The 50-request eval is our main AI quality gate and has rules that were easy to get wrong |
| MCP / tool access | `.mcp.json` (Supabase, project-scoped, read-only) + permissions in `.claude/settings.json` | Agent can inspect the live schema and data without being able to change it |
| Harness / hook / guardrail | `.claude/hooks/guard.py` (PreToolUse), `.claude/hooks/after_edit.py` (PostToolUse) | Blocks editing applied migrations, touching `.env` files, pushing to `master`; reruns unit tests after API edits |
| Automated verification | `.github/workflows/ci.yml` | Every push: API tests against a real Postgres with all migrations, guard tests, web lint, typecheck and build |
| System diagram | `docs/ARCHITECTURE.md` | App + AI workflow in one picture (Mermaid, renders on GitHub) |
| README | `README.md` | Entry point: what it is, live link, how to run and verify, where everything is |
| Evaluation evidence | `docs/EVALUATION.md` | Every number we claim, how it was produced, and how to reproduce it |
| AI-use record | `AI_LOG.md` (exists) | Add an entry for this work |
| Code walkthrough | `docs/WALKTHROUGH.md` | One search request traced through the code, plus the guardrails |

## Steps

1. [x] Audit the repo against the requirements (2026-12-07): only `web/AGENTS.md`
   (Next.js boilerplate) existed; no root instructions, plan, skill, MCP
   config, hooks or CI.
2. [x] `CLAUDE.md` with the rules, each traced to the incident that taught it.
3. [x] Guard hook + tests for every rule it enforces (tests first).
4. [x] Post-edit hook that runs the fast API tests.
5. [x] `.claude/settings.json`: hooks, allow/deny permissions.
6. [x] `.mcp.json`: Supabase MCP, scoped to our project, read-only.
7. [x] Search-eval skill.
8. [x] CI workflow; prove the DB tests run (locally against a throwaway Postgres).
9. [x] Docs: architecture diagram, evaluation evidence, walkthrough, README.
10. [x] `AI_LOG.md` entry; update `HANDOFF.md`.

## How we'll know it works

- Guard tests show each blocked action is blocked and normal work is not.
- The full API suite passes against Postgres with every migration applied,
  so the database tests stop being skipped.
- The CI workflow passes on GitHub for this branch.

## Result (2026-12-07)

All steps done. Locally, the CI sequence on a fresh Postgres 16 applies all
7 migrations, passes 129/129 API tests (none skipped) and 33/33 guard tests,
and the web lint, typecheck and build pass. Two changes from the plan:
the CI database needs a small fixture seed (`.github/ci/fixture_seed.sql`),
because a real seed downloads ~140k rows; and the first DB run exposed two
stale tests, fixed and logged in `AI_LOG.md`. Confirmed on GitHub Actions: https://github.com/simba-razemba/metrobite/actions/runs/47914855500
(the first run failed on missing Next.js route types; fixed, see `AI_LOG.md`).
- Every number in `docs/EVALUATION.md` links to the command that produced it.

## Rubric check (2026-12-07, after the rubric was shared)

| Category (weight) | Evidence | Gap found → added |
| --- | --- | --- |
| Functional integration (20%) | Live site; CI green; e2e 13/13 | none |
| System design and code clarity (15%) | `docs/ARCHITECTURE.md`, `docs/WALKTHROUGH.md` | none |
| Understanding and code ownership (20%) | `docs/WALKTHROUGH.md` | No owner map or Q&A prep → `docs/OWNERSHIP.md` (team to confirm owners) |
| Context, planning, skill quality (15%) | `CLAUDE.md`, this file, `search-eval` skill | Only one skill → `new-migration` skill, recipe tested on a throwaway DB |
| Harness, testing, debugging, evaluation (15%) | Hooks, 46 guard tests, CI, `docs/EVALUATION.md` | none (debugging stories logged in `AI_LOG.md`) |
| Safety, permissions, responsible AI (10%) | Deny list, read-only MCP, guard | Guard stopped *reading* secrets but not *writing* them → secret patterns in the guard + CI scan; admin token compared in constant time |
| Documentation, demo, presentation (5%) | README, deck | Deck didn't show the harness → one slide added |

## Out of scope

- Running the paid search eval in CI (costs money per run; it stays a manual
  gate with a skill, and its results are committed as evidence).
- Playwright end-to-end tests in CI (needs the full Supabase stack in
  Docker); they stay a local step, documented in `HANDOFF.md`.
