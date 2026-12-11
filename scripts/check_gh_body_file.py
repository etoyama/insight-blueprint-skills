#!/usr/bin/env python3
"""PreToolUse hook for Bash: refuse a gh issue or PR call given an existing empty body file (ADR-0091).

The body of issue #410 was once overwritten with nothing. This hook splits the
Bash command into words the way a shell would and exits 2 when a
``gh ... issue|pr`` call, within its own part of the command (up to the next
``;``, ``&``, ``|``, ``<``, ``>``, parenthesis or newline), names with
``--body-file``/``-F`` a file that already exists and holds only whitespace.

It refuses only that. A path the hook does not find as written (a variable,
``~``, any path when the command has a ``cd``), a file the same command names
as another word (it may fill the file first), a missing file (gh fails on it
and writes nothing) and a command it cannot split are let through.
"""

from __future__ import annotations

import json
import os
import shlex
import sys
from pathlib import Path

EXIT_ALLOW = 0
EXIT_BLOCK = 2
_SEPARATOR_CHARS = "();<>|&\n"


def _words(command: str) -> list[str]:
    # A newline ends a command like ";" does, so it is kept as a separator word.
    lexer = shlex.shlex(
        command.replace("\\\n", " "), posix=True, punctuation_chars=_SEPARATOR_CHARS
    )
    lexer.whitespace = " \t\r"
    lexer.commenters = ""
    lexer.whitespace_split = True
    return list(lexer)


def _body_files(segment: list[str]) -> list[str]:
    paths = []
    for i, word in enumerate(segment):
        if word in ("--body-file", "-F") and i + 1 < len(segment):
            paths.append(segment[i + 1])
        elif word.startswith("--body-file="):
            paths.append(word.removeprefix("--body-file="))
        elif word.startswith("-F") and len(word) > 2:
            paths.append(word[2:])
    return paths


def _mentions(words: list[str], raw: str) -> int:
    return sum(w in (raw, f"--body-file={raw}", f"-F{raw}") for w in words)


def _is_empty_file(path: Path) -> bool:
    return path.is_file() and not path.read_text(encoding="utf-8").strip()


def empty_body_files(command: str, cwd: Path) -> list[str]:
    """The paths in *command* that would hand gh an existing empty file."""
    words = _words(command)
    if "cd" in words:
        return []
    found = []
    segment: list[str] = []
    for word in [*words, ";"]:
        if not word or not set(word) <= set(_SEPARATOR_CHARS):
            segment.append(word)
            continue
        if segment[:1] == ["gh"] and {"issue", "pr"} & set(segment):
            found += [
                raw
                for raw in _body_files(segment)
                if _mentions(words, raw) == 1 and _is_empty_file(cwd / raw)
            ]
        segment = []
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
