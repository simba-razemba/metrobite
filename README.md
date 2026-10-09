# MetroBite

Find cheap, good food near your subway stop. See [`docs/PROPOSAL.md`](docs/PROPOSAL.md) for the full project proposal (problem, architecture, tech stack, timeline, success criteria).

## Structure

- `web/` — Next.js (TypeScript, Tailwind, MapLibre, Recharts) front end, managed with pnpm
- `api/` — FastAPI AI service (plain-English search parsing, meal-plan drafting), managed with uv
- `docs/` — project documentation
- `AI_LOG.md` — running log of AI-assisted development: prompts used and what we had to fix

## Getting started

### Web

```bash
cd web
cp .env.example .env.local
pnpm install
pnpm dev
```

### API

```bash
cd api
cp .env.example .env
uv sync
uv run uvicorn app.main:app --reload
```

### Tests

```bash
# API
cd api && uv run pytest

# Web end-to-end
cd web && pnpm exec playwright test
```
