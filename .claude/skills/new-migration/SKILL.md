---
name: new-migration
description: Add a database change to MetroBite safely - a new table, column, view, trigger, policy or index in Supabase Postgres. Use whenever a feature needs the schema to change, or when tempted to edit a file in supabase/migrations/. Covers naming, row-level security, testing against a throwaway database, and the manual step of running it on the live Supabase before merge.
---

# Adding a migration

Migrations in `supabase/migrations/` run in filename order. The live database
has already run every committed file, so **a committed migration is never
edited**: the change would never reach production, and local and live would
silently differ. The guard hook blocks such edits (CLAUDE.md rule 2); this
skill is the right way round.

## Steps

1. **Name it later than every existing file**, as
   `YYYYMMDDHHMMSS_what_it_does.sql` with today's date, e.g.
   `20261207000000_spot_photos.sql`. Check with `ls supabase/migrations`.
2. **Start with a comment** saying why the change exists and what reads it,
   like `20261201000000_spot_submissions.sql`. Future readers only have this.
3. **Write it safely:**
   - New tables in `public` get `alter table ... enable row level security`
     and explicit policies. Students may only write their own rows
     (`auth.uid() = <owner column>`); anything a moderator decides goes
     through the API with the service role, not a client policy.
   - Data students submit lands in a pending or submissions table, never
     straight in `food_spots` (CLAUDE.md rule 4: the database decides what is
     listed).
   - Add `check` constraints for what must never be stored (negative prices,
     empty names). Unknown is `null`, not 0 (rule 5).
   - Prefer additive changes. Dropping or renaming a column the deployed API
     or web app still reads breaks production between merge and deploy.
4. **Test it on a throwaway database**, the way CI does, never on the live one
   (rule 9):
   ```bash
   createdb mig_test
   psql -d mig_test -v ON_ERROR_STOP=1 -f .github/ci/supabase_stubs.sql
   for f in supabase/migrations/*.sql; do psql -d mig_test -v ON_ERROR_STOP=1 -f "$f"; done
   psql -d mig_test -v ON_ERROR_STOP=1 -f .github/ci/fixture_seed.sql
   cd api && DATABASE_URL=postgresql:///mig_test uv run pytest -q -rs
   ```
   Add a database test for the new behaviour (see
   `api/tests/moderation/test_spot_submissions.py` for the pattern: skip
   without `DATABASE_URL`, clean up the rows you create). If the CI fixture
   needs new rows for it, add them to `.github/ci/fixture_seed.sql`.
5. **Check row-level security as an anonymous user**, not just as `postgres`
   (which bypasses it). The e2e suite's `supabase.spec.ts` does this
   for the existing tables; extend it if the new table is client-readable.
6. **Tell the person, in your reply, that the migration must be run in the
   Supabase SQL Editor before the branch is merged**, and give the file
   name. Merging first deploys code that queries a table the live database
   doesn't have yet. You cannot run it there yourself: the Supabase MCP is
   read-only and `apply_migration` is denied in `.claude/settings.json`.
   After they say it ran, you may confirm with the read-only MCP
   (`list_tables` or `list_migrations`).
7. **Log it** in `AI_LOG.md` (what changed, why, how it was tested) and
   mention it in `HANDOFF.md` if it changes how the data works.

## If a committed migration is wrong

Write a new migration that fixes it (`alter`, `create or replace`, `drop ...
if exists`). Never edit the old file, even to fix a typo in a comment.
