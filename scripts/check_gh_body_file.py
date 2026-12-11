#!/usr/bin/env python3
"""PreToolUse hook for Bash: refuse a gh issue or PR call given an existing empty body file (ADR-0091).

The body of issue #410 was once overwritten with nothing. This hook reads the
Bash command before it runs and exits 2 when a ``gh ... issue|pr`` call names,
with ``--body-file``/``-F``, a file that already exists and holds only
whitespace.

It refuses only that. A path built from a variable or a command, a path after a
``cd``, a file the same command names anywhere else (it may fill the file
first) and a missing file (gh fails on it and writes nothing) are let through.
So is everything when the hook cannot read its input.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

EXIT_ALLOW = 0
EXIT_BLOCK = 2

_GH_ISSUE_OR_PR = re.compile(r"\bgh\b[^\n]*?\s(?:issue|pr)\s")
_BODY_FILE = re.compile(
    r"(?<=\s)(?:--body-file(?:=|\s+)|-F\s*)"
    r"(?:\"([^\"]*)\"|'([^']*)'|([^\s;&|()`'\"]+))"
)


def empty_body_files(command: str, cwd: Path) -> list[str]:
    """The paths in *command* that would hand gh an existing empty file."""
    joined = command.replace("\\\n", " ")
    if re.search(r"(?:^|[\s;&|(])cd\s", joined):
        return []
    found = []
    for line in joined.splitlines():
        if not _GH_ISSUE_OR_PR.search(line):
            continue
        for match in _BODY_FILE.finditer(line):
            raw = next(group for group in match.groups() if group is not None)
            if not raw or raw == "-" or "$" in raw or joined.count(raw) > 1:
                continue
            path = Path(os.path.expanduser(raw))
            target = path if path.is_absolute() else cwd / path
            if target.is_file() and not target.read_text(encoding="utf-8").strip():
                found.append(raw)
    return found


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        command = payload["tool_input"]["command"]
        cwd = Path(payload.get("cwd") or os.getcwd())
        found = empty_body_files(command, cwd)
    except Exception:
        return EXIT_ALLOW
    if not found:
        return EXIT_ALLOW
    print(
        "gh would get an empty body from "
        + ", ".join(found)
        + ". Write the body to the file first, then run gh (ADR-0091).",
        file=sys.stderr,
    )
    return EXIT_BLOCK


if __name__ == "__main__":
    sys.exit(main())
