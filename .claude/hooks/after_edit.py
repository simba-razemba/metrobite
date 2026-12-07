#!/usr/bin/env python3
"""PostToolUse hook: after the agent edits a Python file under api/, rerun
the fast API tests so a break is caught at the edit that caused it.

DATABASE_URL is removed for this run on purpose: the database tests insert
and delete rows, and a shell that has the *live* database URL exported must
never point them at production. Exit code 2 shows the failure to the agent.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    raw = (event.get("tool_input") or {}).get("file_path", "")
    repo_root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".")
    path = Path(raw) if os.path.isabs(raw) else repo_root / raw
    try:
        rel = path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return 0
    if not (rel.startswith("api/") and rel.endswith(".py")):
        return 0

    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"}
    try:
        result = subprocess.run(
            ["uv", "run", "--quiet", "pytest", "-q", "-x", "-p", "no:cacheprovider"],
            cwd=repo_root / "api",
            env=env,
            capture_output=True,
            text=True,
            timeout=150,
        )
    except (OSError, subprocess.TimeoutExpired) as err:
        print(f"after_edit hook could not run the API tests: {err}", file=sys.stderr)
        return 0  # tooling problem, not a test failure: don't block the agent
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-25:])
        print(f"API tests failed after editing {rel}:\n{tail}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
