# Architecture

Two pictures: the running app, and the AI workflow we build it with. Both
render on GitHub (Mermaid).

## 1. The app

```mermaid
flowchart LR
  student([Student's phone or laptop])

  subgraph vercel[Vercel]
    web["Next.js 16 web app<br/>web/src/app/*"]
  end

  subgraph render[Render]
    api["FastAPI service<br/>api/app/main.py"]
    parse["AI search parser<br/>app/search/filters.py"]
    plan["AI meal-plan drafter<br/>app/mealplan/draft.py"]
    query["Search SQL + ranking<br/>app/search/query.py"]
    mod["Moderation<br/>app/moderation/*"]
  end

  subgraph supa[Supabase]
    auth[Auth]
    db[("Postgres + RLS<br/>stations, food_spots,<br/>distances, prices,<br/>reports, plans")]
  end

  claude[[Claude API]]
  open[(NYC Open Data:<br/>MTA stations,<br/>DOHMH inspections;<br/>OpenStreetMap hours)]
  seed["Seed scripts<br/>app/seed/*"]

  student --> web
  web -- "sign-in, favorites, plans,<br/>price & spot submissions (RLS)" --> supa
  web -- "parse / search / meal plan" --> api
  api --> parse --> claude
  api --> plan --> claude
  api --> query --> db
  plan -. "only ids from the<br/>candidates we sent" .-> query
  api --> mod --> db
  open --> seed --> db
```

**The AI suggests, the database decides.** The parser turns "cheap halal
near Union Square under ten bucks" into filters the student reviews and can
change; the rows always come from SQL. The meal-plan drafter only picks from
candidate spots we fetched from the database, and any id it returns that we
didn't send is dropped (`app/mealplan/draft.py:102-107`). If Claude is down or
unconfigured, search falls back to manual filters and the meal plan to the
top-ranked spot per day.

## 2. The AI workflow harness

How a coding agent (Claude Code) works on this repo, and what stops it from
repeating mistakes we've already made.

```mermaid
flowchart TB
  person([Person: asks, reviews, merges])
  agent{{Claude Code session}}

  subgraph context[What the agent reads]
    claudemd["CLAUDE.md<br/>10 rules, each from a logged incident"]
    planmd["PLAN.md<br/>plan before code, ticked as it lands"]
    handoff["HANDOFF.md / AI_LOG.md<br/>current state, history"]
    skill["Skills: search-eval, new-migration<br/>.claude/skills/*/SKILL.md"]
  end

  subgraph control[What the agent may touch]
    perms[".claude/settings.json<br/>allow / ask / deny"]
    mcp["Supabase MCP (.mcp.json)<br/>one project, read_only=true"]
  end

  subgraph hooks[Checks the harness runs automatically]
    pre["PreToolUse: guard.py<br/>blocks: editing applied migrations,<br/>reading .env files, writing real keys,<br/>pushing to master, force-push"]
    post["PostToolUse: after_edit.py<br/>API file edited → rerun API tests,<br/>failures go back to the agent"]
  end

  ci["GitHub Actions CI<br/>.github/workflows/ci.yml<br/>Postgres + all migrations → 129 API tests,<br/>46 guard tests, secret scan,<br/>web lint / tsc / build"]
  manual["Manual gates<br/>paid 50-request eval (skill),<br/>Playwright e2e 13 tests,<br/>usability test"]

  person --> agent
  context --> agent
  agent --> perms
  perms --> pre
  pre -- "exit 2: blocked, reason shown" --> agent
  pre -- allowed --> tool[Tool runs: edit / bash / MCP]
  tool --> post
  post -- "tests fail: told to fix" --> agent
  agent -- "push feature branch" --> ci
  ci --> person
  manual --> person
  person -- "merge to master<br/>(only a person)" --> master[(master → Vercel + Render)]
```

Each layer catches what the one before can miss: instructions can be
ignored, so permissions and hooks enforce the important ones; hooks only see
an agent's own tool calls, so CI checks every push no matter who wrote it;
CI can't judge AI quality or usability, so the eval and the user test stay
as deliberate, recorded manual gates.
