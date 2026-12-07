#!/usr/bin/env python3
"""PreToolUse guard for Claude Code in the MetroBite repo.

Blocks, before they happen, the mistakes CLAUDE.md rules 1-3 describe:

- editing a migration that is already committed (it may be live already),
- reading or writing a real .env file (secrets; .env.example is fine),
- pushing to master/main, or force-pushing (force-with-lease is allowed),
- writing a real key or a remote database password into a file or command.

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

# Real credentials, by the shapes our providers use. A placeholder like
# "sk-ant-..." is too short to match; the anon key (a public JWT) is not listed.
SECRET_PATTERNS = {
    "an Anthropic API key": r"sk-ant-[A-Za-z0-9_-]{20,}",
    "a Brevo key": r"xkeysib-[A-Za-z0-9]{20,}|xsmtpsib-[A-Za-z0-9]{20,}",
    "a Supabase secret key": r"sb_secret_[A-Za-z0-9_-]{20,}",
    # A Postgres URL with a password, unless the host is this machine.
    "a database URL with a password": (
        r"postgres(?:ql)?://[^:/\s@]+:(?!PASSWORD@|\[?YOUR)[^@\s]+@(?!localhost\b|127\.0\.0\.1\b|HOST\b)[\w.-]+"
    ),
}


def find_secret(text: str) -> str | None:
    for label, pattern in SECRET_PATTERNS.items():
        if re.search(pattern, text):
            return label
    return None


def secret_reason(label: str) -> str:
    return (
        f"Blocked: this would put {label} into a file or command (CLAUDE.md rule 3). "
        "Read it from the environment instead, and have the person set the value. "
        "If it came from the chat, tell them to replace that key."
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
        written = " ".join(
            str(tool_input.get(key) or "") for key in ("content", "new_string", "new_source")
        ) + " ".join(str(e.get("new_string") or "") for e in tool_input.get("edits") or [])
        if label := find_secret(written):
            return secret_reason(label)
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
    if label := find_secret(cmd):
        return secret_reason(label)
    # Split on the raw command (newlines included) before tidying whitespace;
    # tidying first glued separate lines into one part (see test_guard.py).
    for part in re.split(r"&&|\|\||;|\n", command):
        part = " ".join(part.split())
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
