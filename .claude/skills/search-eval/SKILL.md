---
name: search-eval
description: Run, read and record MetroBite's 50-request search-accuracy eval (the AI search assistant's quality gate, target 45/50). Use after any change to api/app/search/filters.py, the model, or api/evals/search_cases.json, before merging, or when asked whether AI search accuracy still meets the success criterion.
---

# Search-accuracy eval

The proposal's success criterion: the AI search assistant turns at least
**45 of 50** plain-English requests (90%) into the right filters. This skill
runs that check, interprets the failures honestly and records the result.

## When to run it

- Any change to `api/app/search/filters.py` (the prompt, `SearchFilters`
  fields, the model or its settings).
- Any change to `api/evals/search_cases.json` or the scorer in
  `api/app/evals/search_accuracy.py`.
- Before a demo or submission, to confirm the number you will quote.

## Steps

1. **Check the free tests first.** They cover the scorer and need no key:
   ```bash
   cd api && uv run pytest -q tests/test_search_accuracy_eval.py
   ```
2. **Ask before the paid run.** It calls the real model 50 times (a few cents
   to under a dollar). It needs `ANTHROPIC_API_KEY` in the environment or
   `api/.env`; never print or read that file (CLAUDE.md rule 3). For a quick
   smoke test, add `--limit 5`.
   ```bash
   cd api && uv run python -m app.evals.search_accuracy
   ```
3. **Read every FAIL line** and sort each one into exactly one bucket:
   - **Prompt problem**: the model followed our instructions and they were
     wrong or unclear (e.g. the prompt once listed "vegan" as a cuisine).
     Fix `SYSTEM_PROMPT` or the field descriptions in `filters.py`.
   - **Scorer problem**: the answer is right and the scorer is provably wrong
     (e.g. it once ignored "23" as too short to match "23rd St"). Fix the
     scorer *and add a unit test* for that case.
   - **Judgement call**: a reasonable reading the case didn't expect (e.g.
     "nut-free snacks" → food "snacks"). Leave it, and say so.
   - **Model mistake**: a clear misreading. Note it; tune only if it is a
     pattern across several cases, not to win one case.
4. **Never edit an expected answer to match what the model said**
   (CLAUDE.md rule 6). An expected answer changes only if it was wrong for a
   student, and the change and its reason go in `AI_LOG.md`.
5. **Re-run after any fix** and keep both numbers (before and after).
6. **Record it:**
   - Commit the CSV the run wrote (`api/research/search_accuracy_<date>.csv`)
     as evidence.
   - Add an `AI_LOG.md` entry: score, each failure and its bucket, what
     changed.
   - Update the search-accuracy row in `docs/EVALUATION.md`.

## Reading the result honestly

The prompt has been tuned against these same 50 requests, so the score is an
upper bound for new phrasings. When you report it, say so, and prefer adding
fresh requests from real students (the usability test's fresh-request log)
over tuning further on the old 50. A score of 49/50 with an explained
judgement call is a better result to report than 50/50 reached by tuning to
the last case.
