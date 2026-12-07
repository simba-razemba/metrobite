# Code walkthrough

Follow one request through the code, then see how the harness guards the
work. Line numbers are as of 2026-12-07; the function names are the stable
anchors.

## 1. "cheap halal near Union Square under ten bucks"

**Step 1: the student types a request** on `/search`.
`web/src/app/search/page.tsx` `runParse` (around line 135) calls
`parseSearchQuery` in `web/src/lib/api.ts:87`, which POSTs to the API.

**Step 2: Claude turns words into filters.** `api/app/main.py:48`
`parse_search_query` calls `parse_query` (`api/app/search/filters.py:79`).
That uses the Messages API's structured output with a Pydantic model,
`SearchFilters`, so the answer is always typed JSON:
`station_query="Union Square"`, `max_price_cents=1000`, `cuisine="halal"`.
The `SYSTEM_PROMPT` (line 16) says what goes where: dishes go in `cuisine`,
needs like vegan go in `dietary_tags`. That rule came from the eval's first
run (39/50), see `AI_LOG.md` 2026-11-30.
Errors become a readable 502 or 503, never a bare 500, so the page can offer
manual filters.

**Step 3: the student reviews the filters.** The page shows them as an
editable form (`setStep("reviewing")`). Nothing is searched until the
student confirms. This is the "AI suggests" half.

**Step 4: the database decides.** `GET /search/results`
(`api/app/main.py:80`) runs in two parts:

- `find_station` (`api/app/search/query.py:29`) tries a name match first,
  then trigram similarity (`pg_trgm`). That is how "Union Square" finds the
  MTA's "14 St-Union Sq".
- `search_near_station` (line 188) builds the SQL:
  - Only `active` spots, joined to `spot_station_distances` for this
    station.
  - The budget rule at lines 221-226: a spot passes with a known price
    under the cap. A spot with no known price passes only if its cuisine's
    typical price (view `cuisine_price_estimates`) is under the cap. That
    spot is shown grey as "$7–$11 est." and marked "likely within budget"
    (CLAUDE.md rule 5).
  - Cuisine also matches names, because the city data has no "Halal"
    cuisine.
  - Open now and open late hide only spots known to be closed. Unknown
    hours stay.

**Step 5: render.** `web/src/components/SpotCard.tsx` shows the price, or
an estimate labelled "est." (line 18), the walk time, open status and
health grade. Signed-in students can save a favorite, report a closed spot,
or submit a price. Those go straight to Supabase under row-level security.

## 2. The meal plan: where the AI could invent a place

`POST /meal-plan/draft` (`api/app/main.py:147`) runs in three steps:

1. `build_day_candidates` (`app/mealplan/candidates.py:31`) runs the same
   search for each day's station within that day's share of the budget.
2. `draft_meal_plan` (`app/mealplan/draft.py:80`) sends Claude only those
   candidates, with ids and prices. Estimated prices are written as
   "estimated $X–$Y", so the model can't present a guess as a fact.
3. **The check (`draft.py:102-107`):** any `spot_id` the model returns that
   isn't among that day's candidates is dropped.
   `assemble_entries` (`app/mealplan/assemble.py`) fills any day left empty
   with the top-ranked candidate, marked `fallback_top_ranked`. With no API
   key, or when Claude fails, every day uses that fallback, so a plan is
   always drafted from real rows.

## 3. Community data and moderation

- Price submissions go into `price_submissions`; a database trigger sets the
  spot's price to the median.
- Two different students reporting a spot "closed" flips it to `flagged`,
  which hides it from search. See migration
  `20261130000000_flag_spot_after_closed_reports.sql`.
- New spots land in `spot_submissions` as `pending`. On `/moderate`, a
  person approves them (`app/moderation/spot_submissions.py:60`). Approval
  creates the spot and links it to every station within 1.2 km; a pin with
  no station in range can't be approved.

## 4. The harness around the code

| File | What it does | Try it |
| --- | --- | --- |
| `CLAUDE.md` | 10 rules the agent reads every session, each from an incident in `AI_LOG.md` | Open a Claude Code session in the repo |
| `.claude/settings.json` | Hooks. Permissions: tests and git reads allowed; DB SQL and the paid eval need asking; `.env` reads, pushes to master and Supabase writes denied | `cat .claude/settings.json` |
| `.claude/hooks/guard.py` | PreToolUse. `check()` returns a reason to block, or `None`. Exit code 2 shows the reason to the agent | `echo '{"tool_name":"Bash","tool_input":{"command":"git push origin master"}}' \| python3 .claude/hooks/guard.py; echo $?` prints the reason, then `2` |
| `.claude/hooks/test_guard.py` | 46 tests. Each blocked action is blocked, and similar normal work is not | `cd api && uv run pytest ../.claude/hooks` |
| `.claude/hooks/after_edit.py` | PostToolUse. After an `api/**/*.py` edit it reruns the API tests, with `DATABASE_URL` removed so they can never hit the live DB. On failure it exits 2 with the output | Break a function, then watch the agent get told |
| `.mcp.json` | Supabase MCP for this one project, `read_only=true`, so the agent can inspect the live schema but cannot change it | First use asks you to sign in to Supabase |
| `.claude/skills/new-migration/SKILL.md` | The right way to change the schema: a new later-dated file, RLS, a throwaway-DB test, and a person runs it on live Supabase before merge | Ask the agent to add a column |
| `.github/ci/scan_secrets.py` | Same key patterns as the guard, over every tracked file, in CI. Prints the file and the kind of key, never the value | `python3 .github/ci/scan_secrets.py` |
| `.claude/skills/search-eval/SKILL.md` | How to run the 50-request eval, classify failures and record them, without "fixing" expected answers | Ask the agent "does search still meet 45/50?" |
| `.github/workflows/ci.yml` | On every push: Postgres 16, `.github/ci/supabase_stubs.sql`, every migration in order, `.github/ci/fixture_seed.sql`, then all API tests (the job fails if any are skipped), the guard tests, and web lint, types and build | The Actions tab on GitHub |

### Why the guard's regex looks the way it does

The first version blocked any shell command that wrote anything while
mentioning `supabase/migrations/`. It blocked us while we were building this
harness: a heredoc writing `.github/ci/supabase_stubs.sql` had that path in
a comment. We narrowed the rule to the redirect target, or to the arguments
of `sed -i`, `rm`, `mv`, `truncate` and `tee`, and added two regression
tests: running migrations into a database is allowed, and writing another
file that mentions the folder is allowed. This is the loop we want: a
mistake becomes a test.
