#!/usr/bin/env python3
"""PreToolUse hook for Bash: refuse a gh call that would write an empty body (ADR-0091).

A subagent once wiped an issue body with ``gh issue edit --body-file`` and an
empty file. This hook reads the Bash command before it runs and exits 2 when a
``gh issue|pr edit|create|comment`` would send an empty body: an empty or
missing ``--body-file``/``-F``, or an empty ``--body``/``-b``.

It refuses only what it can judge. A body from stdin (``-``), a path holding a
shell variable, and a file the same command writes first (the hook runs before
the command, so that file does not exist yet) are let through. Any error in the
hook itself lets the command through: it is a guard against one accident, not
a gate.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

EXIT_ALLOW = 0
EXIT_BLOCK = 2

_GH_WRITE = re.compile(r"\bgh\s+(?:issue|pr)\s+(?:edit|create|comment)\b[^\n;&|]*")
_FILE_FLAGS = ("--body-file", "-F")
_TEXT_FLAGS = ("--body", "-b")


def _flag_values(args: list[str], flags: tuple[str, ...]) -> list[str]:
    values = []
    for i, arg in enumerate(args):
        for flag in flags:
            if arg == flag and i + 1 < len(args):
                values.append(args[i + 1])
            elif arg.startswith(flag + "="):
                values.append(arg[len(flag) + 1 :])
    return values


def _written_by(command: str, path: str) -> bool:
    return re.search(r">>?\s*['\"]?" + re.escape(path) + r"\b", command) is not None


def problems(command: str, cwd: Path) -> list[str]:
    """What would make each gh write in *command* send an empty body."""
    found = []
    for match in _GH_WRITE.finditer(command):
        try:
            args = shlex.split(match.group(0))
        except ValueError:
            continue
        for value in _flag_values(args, _TEXT_FLAGS):
            if not value.strip():
                found.append("an empty --body")
        for raw in _flag_values(args, _FILE_FLAGS):
            path = os.path.expanduser(os.path.expandvars(raw))
            if raw == "-" or "$" in path or _written_by(command, raw):
                continue
            target = Path(path) if Path(path).is_absolute() else cwd / path
            if not target.is_file():
                found.append(f"--body-file {raw} does not exist")
            elif not target.read_text(encoding="utf-8").strip():
                found.append(f"--body-file {raw} is empty")
    return found


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if payload.get("tool_name") != "Bash":
            return EXIT_ALLOW
        command = payload.get("tool_input", {}).get("command", "")
        cwd = Path(payload.get("cwd") or os.getcwd())
        found = problems(command, cwd)
    except Exception:
        return EXIT_ALLOW
    if not found:
        return EXIT_ALLOW
    print(
        "gh would write an empty body: "
        + "; ".join(found)
        + ". Write the body to the file first, then run gh (ADR-0091).",
        file=sys.stderr,
    )
    return EXIT_BLOCK


if __name__ == "__main__":
    sys.exit(main())
