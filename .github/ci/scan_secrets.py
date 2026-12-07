"""Fail if any tracked file contains a real credential (CLAUDE.md rule 3).

Uses the same patterns as the agent's guard hook (.claude/hooks/guard.py),
so CI catches a key however it got in: by an agent, a person or a merge.
Prints the file and the kind of secret, never the value.

    python3 .github/ci/scan_secrets.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / ".claude/hooks"))

import guard  # noqa: E402

SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".ico", ".webp", ".woff", ".woff2"}


def main() -> int:
    files = subprocess.run(
        ["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    found = 0
    for name in files:
        path = REPO / name
        if path.suffix.lower() in SKIP_SUFFIXES or not path.is_file():
            continue
        label = guard.find_secret(path.read_text(errors="ignore"))
        if label:
            print(f"{name}: looks like {label}")
            found += 1
    print(f"Scanned {len(files)} tracked files: {found} with secrets.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
