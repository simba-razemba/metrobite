"""Tests for .claude/hooks/guard.py.

Run from the api folder (uses its pytest):  cd api && uv run pytest ../.claude/hooks
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent
REPO = HOOKS.parent.parent
sys.path.insert(0, str(HOOKS))

import guard  # noqa: E402

COMMITTED_MIGRATION = sorted((REPO / "supabase/migrations").glob("*.sql"))[0]


def blocked(tool: str, **tool_input) -> bool:
    return guard.check(tool, tool_input, REPO) is not None


# --- Rule 2: migrations are append-only -------------------------------------


def test_editing_a_committed_migration_is_blocked() -> None:
    assert blocked("Edit", file_path=str(COMMITTED_MIGRATION))
    assert blocked("Write", file_path=str(COMMITTED_MIGRATION.relative_to(REPO)))


def test_writing_a_new_migration_is_allowed() -> None:
    assert not blocked("Write", file_path=str(REPO / "supabase/migrations/20991231000000_new_thing.sql"))


def test_reading_a_migration_is_allowed() -> None:
    assert not blocked("Read", file_path=str(COMMITTED_MIGRATION))


@pytest.mark.parametrize(
    "command",
    [
        "sed -i 's/a/b/' supabase/migrations/20261001000000_init.sql",
        "echo 'drop table x;' >> supabase/migrations/20261001000000_init.sql",
        "rm supabase/migrations/20261001000000_init.sql",
    ],
)
def test_changing_migrations_from_the_shell_is_blocked(command: str) -> None:
    assert blocked("Bash", command=command)


def test_listing_migrations_is_allowed() -> None:
    assert not blocked("Bash", command="ls supabase/migrations/ && npx supabase migration up")


def test_running_migrations_into_a_database_is_allowed() -> None:
    command = 'for f in supabase/migrations/*.sql; do psql -d ci -f "$f" >/dev/null || break; done'
    assert not blocked("Bash", command=command)


def test_writing_another_file_that_mentions_migrations_is_allowed() -> None:
    # Regression: a heredoc into .github/ci/ whose text names the folder was blocked.
    command = "cat > .github/ci/stubs.sql <<'EOF'\n-- lets supabase/migrations/ run on plain Postgres\nEOF"
    assert not blocked("Bash", command=command)


# --- Rule 3: secrets ---------------------------------------------------------


@pytest.mark.parametrize("path", ["api/.env", "api/.env.production", "/home/x/metrobite/web/.env.local"])
def test_env_files_are_blocked_for_read_and_write(path: str) -> None:
    assert blocked("Read", file_path=path)
    assert blocked("Edit", file_path=path)


def test_env_example_is_allowed() -> None:
    assert not blocked("Read", file_path="api/.env.example")
    assert not blocked("Edit", file_path="web/.env.example")


@pytest.mark.parametrize(
    "command",
    ["cat api/.env.production", "grep DATABASE_URL .env", "source api/.env", "head -3 web/.env.local"],
)
def test_printing_env_files_is_blocked(command: str) -> None:
    assert blocked("Bash", command=command)


def test_a_script_that_mentions_env_files_then_greps_something_else_is_allowed() -> None:
    # Regression: newlines were collapsed before the command was split into
    # parts, so "grep" on one line and the words ".env files" on another
    # counted as grepping an env file.
    command = "python3 - <<'EOF'\nprint('blocks reading .env files')\nEOF\ngrep -n Blocked docs/EVALUATION.md"
    assert not blocked("Bash", command=command)


def test_grepping_an_env_file_on_a_later_line_is_still_blocked() -> None:
    assert blocked("Bash", command="cd api\ngrep KEY .env")


@pytest.mark.parametrize(
    "command",
    ["cp .env.example .env", "cat api/.env.example", "uv run pytest -q", "grep -rn environ api/app"],
)
def test_ordinary_commands_are_allowed(command: str) -> None:
    assert not blocked("Bash", command=command)


# Fake keys, built at runtime so this file itself never contains one.
FAKE_ANTHROPIC = "sk-ant-api03-" + "x" * 40
FAKE_BREVO = "xkeysib-" + "a1" * 32 + "-AbCdEf"
FAKE_SUPABASE = "sb_secret_" + "Q" * 30
LIVE_DB = "postgresql://postgres.abcdefgh:" + "hunter2pass" + "@aws-0-us-east-1.pooler.supabase.com:5432/postgres"


@pytest.mark.parametrize("secret", [FAKE_ANTHROPIC, FAKE_BREVO, FAKE_SUPABASE, LIVE_DB])
def test_writing_a_secret_into_a_file_is_blocked(secret: str) -> None:
    assert blocked("Write", file_path="api/app/config.py", content=f'KEY = "{secret}"')
    assert blocked("Edit", file_path="README.md", old_string="x", new_string=secret)


@pytest.mark.parametrize("secret", [FAKE_ANTHROPIC, LIVE_DB])
def test_putting_a_secret_in_a_command_is_blocked(secret: str) -> None:
    assert blocked("Bash", command=f"curl -H 'x-api-key: {secret}' https://api.example.com")


@pytest.mark.parametrize(
    "text",
    [
        "DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:54322/postgres",
        "DATABASE_URL: postgresql://postgres:postgres@localhost:5432/ci",
        "ANTHROPIC_API_KEY=sk-ant-...",
        "postgresql://USER:PASSWORD@HOST:5432/postgres",
        "NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiJ9.eyJyb2xlIjoiYW5vbiJ9.abc",
    ],
)
def test_placeholders_and_local_databases_are_allowed(text: str) -> None:
    assert not blocked("Write", file_path="api/.env.example", content=text)


# --- Rule 1: branches --------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "git push origin master",
        "git push -u origin main",
        "git push origin HEAD:master",
        "git add -A && git commit -m x && git push origin master",
        "git push --force origin my-branch",
        "git push -f",
    ],
)
def test_pushing_to_master_or_forcing_is_blocked(command: str) -> None:
    assert blocked("Bash", command=command)


@pytest.mark.parametrize(
    "command",
    [
        "git push -u origin ai-workflow-harness",
        "git push --force-with-lease origin fix-prices",
        "git checkout master && git pull",
    ],
)
def test_feature_branch_pushes_are_allowed(command: str) -> None:
    assert not blocked("Bash", command=command)


# --- The hook as Claude Code runs it ----------------------------------------


def run_hook(event: dict) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HOOKS / "guard.py")],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env={"CLAUDE_PROJECT_DIR": str(REPO), "PATH": "/usr/bin:/bin"},
    )


def test_hook_exits_2_with_a_reason_when_blocking() -> None:
    result = run_hook({"tool_name": "Bash", "tool_input": {"command": "git push origin master"}})
    assert result.returncode == 2
    assert "CLAUDE.md rule 1" in result.stderr


def test_hook_exits_0_when_allowing() -> None:
    result = run_hook({"tool_name": "Bash", "tool_input": {"command": "uv run pytest -q"}})
    assert result.returncode == 0


def test_hook_ignores_malformed_input() -> None:
    result = subprocess.run([sys.executable, str(HOOKS / "guard.py")], input="not json", capture_output=True, text=True)
    assert result.returncode == 0
