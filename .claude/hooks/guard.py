#!/usr/bin/env python3
"""PreToolUse guard for Claude Code in the MetroBite repo.

Blocks, before they happen, the mistakes CLAUDE.md rules 1-3 describe:

- editing a migration that is already committed (it may be live already),
- reading or writing a real .env file (secrets; .env.example is fine),
- pushing to master/main, or force-pushing (force-with-lease is allowed).

Claude Code sends the tool call as JSON on stdin. Exit code 2 blocks the
call and shows our message to the agent; exit 0 lets it through.
Stdlib only, so it runs anywhere without installing anything.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
MIGRATIONS_DIR = "supabase/migrations/"

# A path token naming a real env file: .env, .env.local, api/.env.production ...
# but not .env.example.
ENV_FILE = r"(?:^|[\s/'\"=])\.env(?:\.(?!example\b)[\w.-]+)?(?=$|[\s'\";|&)])"
READ_COMMANDS = r"\b(?:cat|less|more|head|tail|grep|egrep|rg|awk|sed|source|xxd|od|base64|strings|bat|nl)\b"
# Only the thing being written counts: a redirect's own target, or an argument
# of sed -i / rm / mv / truncate / tee before the next separator or heredoc.
# (Text that merely mentions the folder, e.g. inside a heredoc, is fine.)
SHELL_WRITE_TO_MIGRATION = (
    r"(?:>>?\s*['\"]?[^\s|;&<>'\"]*"
    r"|(?:\bsed\s+(?:-\w*\s+)*-i\S*|\brm\b|\bmv\b|\btruncate\b|\btee\b)[^|;&<>]*)"
    + re.escape(MIGRATIONS_DIR)
)


def is_env_file(path: str) -> bool:
    name = Path(path).name
    return (name == ".env" or name.startswith(".env.")) and name != ".env.example"


def is_committed(path: Path, repo_root: Path) -> bool:
    try:
        rel = path.resolve().relative_to(repo_root.resolve())
    except ValueError:
        return False
    result = subprocess.run(
        ["git", "ls-files", "--error-unmatch", str(rel)],
        cwd=repo_root,
        capture_output=True,
    )
    return result.returncode == 0


def check_path_tool(tool_name: str, tool_input: dict, repo_root: Path) -> str | None:
    raw = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path") or ""
    if not raw:
        return None
    if is_env_file(raw):
        return (
            f"Blocked: {tool_name} on {raw}. .env files hold secrets (CLAUDE.md rule 3). "
            "Use .env.example for names, and ask the person to set values themselves."
        )
    if tool_name in EDIT_TOOLS:
        path = Path(raw) if os.path.isabs(raw) else repo_root / raw
        posix = path.as_posix()
        if MIGRATIONS_DIR in posix and posix.endswith(".sql") and path.exists() and is_committed(path, repo_root):
            return (
                f"Blocked: {raw} is a committed migration and may already be applied to the live "
                "database (CLAUDE.md rule 2). Add a new, later-dated migration instead."
            )
    return None


def check_bash(command: str) -> str | None:
    cmd = " ".join(command.split())
    for part in re.split(r"&&|\|\||;|\n", cmd):
        part = part.strip()
        if re.match(r"^git\s+push\b", part):
            if re.search(r"(?:^|\s)(?:--force(?!-with-lease)\b|-f\b)", part):
                return "Blocked: force-push rewrites shared history (CLAUDE.md rule 1). Use --force-with-lease only if a person asked."
            if re.search(r"(?:\s|:)(?:master|main)\b", part):
                return "Blocked: pushing to master/main (CLAUDE.md rule 1). Push a feature branch; a person merges it."
        if re.search(READ_COMMANDS, part) and re.search(ENV_FILE, part):
            return "Blocked: reading a .env file would print secrets (CLAUDE.md rule 3)."
    if re.search(SHELL_WRITE_TO_MIGRATION, cmd):
        return (
            "Blocked: changing files in supabase/migrations/ from the shell (CLAUDE.md rule 2). "
            "Add a new migration file with the Write tool instead."
        )
    return None


def check(tool_name: str, tool_input: dict, repo_root: Path) -> str | None:
    """Return a reason to block this tool call, or None to allow it."""
    if tool_name == "Bash":
        return check_bash(tool_input.get("command", ""))
    if tool_name in EDIT_TOOLS or tool_name == "Read":
        return check_path_tool(tool_name, tool_input, repo_root)
    return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0  # not ours to judge; never break the session on bad input
    repo_root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".")
    reason = check(event.get("tool_name", ""), event.get("tool_input") or {}, repo_root)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
