# AI Log

Running log of prompts used with AI coding tools (Claude Code, GitHub Copilot) during MetroBite development: what we asked, what came back, and what we had to fix. Newest entries at the top.

## 2026-10-09 — Repo scaffolding

- **Who:** Simbarashe, via Claude Code
- **Prompt:** Scaffold a standalone `metrobite` repo: Next.js + TypeScript + Tailwind + MapLibre + Recharts in `/web` (pnpm), FastAPI in `/api` (uv), smoke tests for both (Playwright, pytest), `.env.example` stubs for Supabase/Anthropic, `docs/PROPOSAL.md`, this log.
- **Outcome:** Worked well end-to-end. `create-next-app` and `uv init` did almost all of the boilerplate correctly on the first pass.
- **Had to fix:** `pnpm`'s global npm install was silently blocked by npm's `allowScripts` guard (no postinstall shim), which made the first `create-next-app` run fail with "pnpm is not recognized." Reinstalled pnpm with `--allow-scripts=pnpm` to fix. Also had to find `uv`'s install location manually — `pip install uv` put it under the Python user Scripts dir, which wasn't yet on the shell's `PATH`.
