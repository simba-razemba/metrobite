# Code ownership and Q&A prep

The rubric gives 20% to *understanding and code ownership*: each of us
should be able to explain, without notes, why the code is the way it is.
This page gives each area an owner, lists the questions a reviewer is likely
to ask with short answers and where to look, and includes a two-minute live
demo of the harness.

> Owners as confirmed by the team on 2026-12-07 (the same split as the
> report's team table). Everyone should still be able to answer the
> questions in sections 1 to 3.

## Who owns what

| Area | Key files | Owner |
| --- | --- | --- |
| Student side: login, search screen with map and filters, favorites, "my spots" / add a spot | `web/src/app/{login,signup,search,favorites,spots}`, `web/src/components/*`, `web/src/lib/api.ts` | Ingrid Razemba |
| AI search assistant (plain English → filters, the review step) | `api/app/search/filters.py`, `web/src/app/search/page.tsx` | Ingrid Razemba |
| Data model and seed data pipeline (stations, spots, prices, estimates, hours) | `supabase/migrations/*`, `api/app/seed/*` | Simbarashe Razemba |
| Search and scoring API, recommendations | `api/app/search/query.py`, `scoring.py`, `hours.py`, `api/app/main.py` | Simbarashe Razemba |
| The 50-request search eval | `api/app/evals/search_accuracy.py`, `api/evals/search_cases.json` | Simbarashe Razemba |
| Budget meal-plan assistant and weekly plan view | `api/app/mealplan/*`, `web/src/app/plan` | Muziwandile Moyo |
| Community reports and moderation | `api/app/moderation/*`, `web/src/app/moderate`, migration `20261130000000_flag_spot_after_closed_reports.sql` | Muziwandile Moyo |
| AI workflow harness: CLAUDE.md, hooks, skills, MCP, CI | `CLAUDE.md`, `.claude/*`, `.mcp.json`, `.github/*` | Everyone (Muziwandile presents) |

The proposal also listed campus settings (Muziwandile); that page was not
built, see `HANDOFF.md`, "Still to do", item 4.

## 1. The product

**Why does the AI not search the database itself?**
It turns words into filters (`filters.py`, a typed `SearchFilters` via
structured output). The student reviews them, and SQL picks the rows
(`query.py: search_near_station`). An AI can't invent a restaurant this way,
and search still works with manual filters when Claude is down.

**What stops the meal-plan AI from inventing a place?**
We send it only candidate spots from the database, with their ids. Any id it
returns that we didn't send is dropped (`mealplan/draft.py:102-107`), and an
empty day falls back to the top-ranked real candidate
(`mealplan/assemble.py`).

**How does "Union Square" find "14 St-Union Sq"?**
`find_station` tries a name match first, then Postgres trigram similarity
(`pg_trgm`, threshold 0.3, `query.py:26`), which compares shared letter
sequences.

**Why is distance a separate table rather than computed per query?**
A spot is near several stations, each at a different distance.
`spot_station_distances` stores each spot–station pair within 1.2 km,
computed once at seed time (haversine, 80 m per minute walking, in
`seed/distances.py`). Search is then a simple indexed join. PostGIS would be
the next step at citywide scale.

**Where do prices come from, and what if we don't know one?**
There are three sources, recorded in `price_source`:

- `hand_checked`: researched by us.
- `community`: the median of student submissions, kept up to date by a
  database trigger.
- `unknown`.

Unknown prices are never shown as fact. If the cuisine has at least 10
priced businesses, the card shows a grey range labelled "est." (view
`cuisine_price_estimates`). Otherwise it shows nothing.

**Why can a spot with no known price appear in a "$10" search?**
Only if its cuisine's typical price is under $10. It is then marked "likely
within budget" and labelled "est.". Spots with neither a price nor an
estimate are excluded.

**How does a closed spot disappear?**
Once two *different* students report it closed, a trigger flips it to
`flagged`, and search only shows `active` spots. Two reporters, so one
mistaken or malicious report can't remove a spot. A moderator can restore
it.

**What's the security model?**
- Supabase row-level security: students can only write their own
  favorites, plans, reports and submissions. The e2e test `supabase.spec.ts`
  checks this with the public anon key.
- Moderation goes through the API with an `ADMIN_TOKEN`, compared in
  constant time.
- New spots wait in `spot_submissions` until a person approves them.

## 2. AI quality and evidence

**How do you know the AI search works?**
Through the 50-request eval (`app/evals/search_accuracy.py`):

- The scorer is strict: an extra filter fails the case.
- Results went 39/50 → 50/50 → 49/50.
- The first fix was our prompt calling "vegan" a cuisine. We also fixed a
  scorer bug, with a test.
- We never changed an expected answer to fit the model.

**Why didn't you fix the last failure?**
For "nut-free snacks" the model set food to "snacks", which is a reasonable
reading. Tuning until every case passes makes the score meaningless,
especially since the prompt was already tuned on these same 50 cases. We
said so, and we check fresh requests in the usability test.

**Name something the AI got wrong that you caught.**
233 researched "meal" prices under $4 were really one item: a $1 oyster, a
$1.25 cinema snack. Each batch had been checked for "is this real", not
"is this a meal". A range check over the whole list caught it. The spots
went back to unknown (`seed/independent_prices.py`, the `MIN_MEAL_CENTS`
rule), and CLAUDE.md rule 8 came from it.

## 3. The harness

**What happens when the agent tries `git push origin master`?**
Claude Code runs `.claude/hooks/guard.py` before the command (PreToolUse,
configured in `.claude/settings.json`). `check_bash` matches the push,
prints the reason and exits with code 2. Claude Code then cancels the call
and shows the agent the reason. The same push is also in the settings
`deny` list, so there are two independent layers.

**Why both a deny list and a hook?**
The deny list matches command prefixes (`git push origin master…`). It
misses `git push -u origin master` and `git push origin HEAD:master`, which
the hook's parser catches. The hook
also explains *why*, so the agent changes course instead of retrying.

**Why can the agent read the live database but not change it?**
The Supabase MCP URL has `project_ref` (our project only) and
`read_only=true` (SQL runs as a read-only user). On top of that,
`apply_migration` and the branch tools are denied in settings, and
`execute_sql` needs a person's approval. Schema changes go through a
migration file that a person runs (skill `new-migration`).

**How do you stop secrets leaking?**
At three points:

1. The guard blocks reading `.env` files.
2. The guard blocks writing anything shaped like a real key into a file or
   a command (Anthropic, Brevo, Supabase secret, remote DB password).
3. CI scans every tracked file with the same patterns
   (`.github/ci/scan_secrets.py`).

The rule came from a real incident: the Brevo key pasted into a chat was
replaced.

**Why does CI fail when tests are skipped?**
The 36 database tests skip without a database. "All green" used to mean
"didn't run". When they first ran in CI, two turned out to be stale since
November 18.

**Why a fixture seed in CI instead of the real data?**
The real seed downloads about 140k rows from NYC Open Data, which is slow,
and any outage there would break our CI. `fixture_seed.sql` has the real
station names the tests look up, plus 22 made-up spots that cover every
case (priced, estimated, unknown, halal, vegan, open, closed).

**What did the harness get wrong, and how did you fix it?**
The first version of the migration guard blocked a legitimate command: a
heredoc whose text mentioned `supabase/migrations/`. We narrowed the rule
to the actual write target and added a regression test. The first CI run
also failed: `tsc` needed Next.js route types that only existed on our
machine. We now run `next typegen` first. Later the guard blocked one of our own
multi-line scripts as "reading .env". It had been collapsing newlines
before splitting the command, so a `grep` on one line and the words ".env
files" on another counted as one command. We wrote a failing test, then
fixed the order. All three are in `AI_LOG.md` (2026-12-07).

## 4. Two-minute live demo of the harness

Run from the repo root:

```bash
echo '{"tool_name":"Bash","tool_input":{"command":"git push origin master"}}' | python3 .claude/hooks/guard.py; echo "exit $?"
```

It prints the block reason and `exit 2`.

```bash
cd api && uv run pytest -q ../.claude/hooks && cd ..
```

It prints 46 passed: each rule blocked, and similar normal work allowed.

```bash
python3 .github/ci/scan_secrets.py
```

It prints "Scanned … tracked files: 0 with secrets."

Then open the green CI run on GitHub: database built from all 7
migrations, 129 API tests, 0 skipped.

Optional, in Claude Code: ask it to "fix a typo in
supabase/migrations/20261012000000_init.sql". The hook blocks the edit, and
the agent proposes a new migration instead (skill `new-migration`).
