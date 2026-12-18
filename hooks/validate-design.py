#!/usr/bin/env python3
"""Pre-write hook: validate design documents and question trees before a write.

Registered as a Claude Code PreToolUse hook for Write/Edit/MultiEdit. It is the
only enforcement point for design-document integrity once the MCP server is gone
(ADR-0001 / Epic 02). The hook is a thin I/O shell: it reconstructs the resulting
YAML, reads the current on-disk document, and delegates the actual checks to the
pure functions in ``insight_blueprint.validate``.

Contract:
- Reads a PreToolUse JSON payload on stdin (``tool_name`` + ``tool_input``).
- Only acts on writes to ``.insight/designs/*_hypothesis.yaml``,
  ``.insight/themes/*_tree.yaml`` (ADR-0024),
  ``.insight/designs/*_journal.yaml`` (ADR-0067: only the marks of design_io
  are checked), ``.insight/designs/*_check.yaml`` (ADR-0070: every write is
  refused), ``.insight/designs/*_precheck.yaml`` (ADR-0094: every write is
  refused; only design_io probe and design_io self-check write it),
  ``.insight/designs/*_runs.yaml`` (ADR-0100: every write is refused; only
  design_io run writes it) and ``.insight/themes/*_delegation.yaml`` (ADR-0086:
  every write is refused); anything else exits 0 (allow).
- On a schema or state-transition violation: prints details to stderr and exits
  2 (block the write).
- On an unexpected internal error: if the target is one of the guarded files,
  exits 2 (fail CLOSED — an unvalidated write is the one thing this hook exists
  to prevent). For any other file it exits 0 (fail open) so a hook bug cannot
  brick unrelated writes.
"""

from __future__ import annotations

import json
import os
import sys
from io import StringIO
from pathlib import Path

# Make the insight_blueprint package importable when run with a bare ``python3``.
# Normally it runs via ``uv run --project`` (plugin) / ``uv run`` (dev) where it is
# already installed; this src fallback is belt-and-suspenders.
# Script lives at <plugin_root>/hooks/validate-design.py → src is one level up.
_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC = _REPO_ROOT / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

EXIT_ALLOW = 0
EXIT_BLOCK = 2

DESIGN_SUFFIX = "_hypothesis.yaml"
TREE_SUFFIX = "_tree.yaml"
JOURNAL_SUFFIX = "_journal.yaml"
CHECK_SUFFIX = "_check.yaml"
PRECHECK_SUFFIX = "_precheck.yaml"
RUNS_SUFFIX = "_runs.yaml"
PROPOSAL_SUFFIX = "_proposal.yaml"
DELEGATION_SUFFIX = "_delegation.yaml"


def _yaml():  # returns a ruamel YAML instance
    from ruamel.yaml import YAML

    yaml = YAML()
    yaml.preserve_quotes = True
    return yaml


def _spellings(file_path: str) -> list[Path]:
    """The paths the file system may read *file_path* as (#316).

    The path as written, with ``..`` and ``.`` folded and made absolute, and
    the path its links lead to. A write through either reaches the same file.
    """
    written = Path(os.path.normpath(os.path.abspath(file_path)))
    return [written, Path(file_path).resolve()]


def _insight_name(file_path: str | None, folder: str, suffix: str) -> str | None:
    """The file name if *file_path* is a ``.insight/{folder}/*{suffix}`` document.

    Names are compared without case: the default file system of macOS reads
    ``.insight/Designs`` as ``.insight/designs``.
    """
    if not file_path:
        return None
    for path in _spellings(file_path):
        if (
            path.name.casefold().endswith(suffix)
            and path.parent.name.casefold() == folder
            and path.parent.parent.name.casefold() == ".insight"
        ):
            return path.name
    return None


def _is_insight_file(file_path: str | None, folder: str, suffix: str) -> bool:
    """True if *file_path* is a ``.insight/{folder}/*{suffix}`` document."""
    return _insight_name(file_path, folder, suffix) is not None


def is_design_file(file_path: str | None) -> bool:
    """True if *file_path* is a ``.insight/designs/*_hypothesis.yaml`` document."""
    return _is_insight_file(file_path, "designs", DESIGN_SUFFIX)


def tree_theme_id(file_path: str | None) -> str | None:
    """The theme a ``.insight/themes/{theme_id}_tree.yaml`` path names, else None."""
    name = _insight_name(file_path, "themes", TREE_SUFFIX)
    return name[: -len(TREE_SUFFIX)] if name is not None else None


def proposal_theme_id(file_path: str | None) -> str | None:
    """The theme a ``.insight/themes/{theme_id}_proposal.yaml`` path names, else None."""
    name = _insight_name(file_path, "themes", PROPOSAL_SUFFIX)
    return name[: -len(PROPOSAL_SUFFIX)] if name is not None else None


def is_journal_file(file_path: str | None) -> bool:
    """True if *file_path* is a ``.insight/designs/*_journal.yaml`` journal."""
    return _is_insight_file(file_path, "designs", JOURNAL_SUFFIX)


def is_check_file(file_path: str | None) -> bool:
    """True if *file_path* is a ``.insight/designs/*_check.yaml`` record of a check."""
    return _is_insight_file(file_path, "designs", CHECK_SUFFIX)


def is_precheck_file(file_path: str | None) -> bool:
    """True if *file_path* is a ``.insight/designs/*_precheck.yaml`` record of a precheck."""
    return _is_insight_file(file_path, "designs", PRECHECK_SUFFIX)


def is_runs_file(file_path: str | None) -> bool:
    """True if *file_path* is a ``.insight/designs/*_runs.yaml`` record of the runs."""
    return _is_insight_file(file_path, "designs", RUNS_SUFFIX)


def is_delegation_file(file_path: str | None) -> bool:
    """True if *file_path* is a ``.insight/themes/*_delegation.yaml`` record."""
    return _is_insight_file(file_path, "themes", DELEGATION_SUFFIX)


def is_guarded_file(file_path: str | None) -> bool:
    return (
        is_design_file(file_path)
        or tree_theme_id(file_path) is not None
        or proposal_theme_id(file_path) is not None
        or is_journal_file(file_path)
        or is_check_file(file_path)
        or is_precheck_file(file_path)
        or is_runs_file(file_path)
        or is_delegation_file(file_path)
    )


def extract_target_path(tool_input: dict) -> str | None:
    """Return the write target. Write/Edit/MultiEdit all use ``file_path``."""
    value = tool_input.get("file_path")
    return value if isinstance(value, str) else None


def _apply_edit(text: str, old: str, new: str, replace_all: bool) -> str:
    """Apply a single Edit replacement, mirroring the Edit tool's semantics."""
    if old == "" or old not in text:
        # Nothing to replace (or a create-style edit we cannot reconstruct);
        # leave the text unchanged. A genuinely invalid edit would be rejected
        # by the Edit tool itself before any write happens.
        return text
    if replace_all:
        return text.replace(old, new)
    return text.replace(old, new, 1)


def reconstruct_content(tool_name: str, tool_input: dict, current_text: str) -> str:
    """Compute the resulting file text for a Write/Edit/MultiEdit operation."""
    if tool_name == "Write":
        content = tool_input.get("content", "")
        return content if isinstance(content, str) else ""

    if tool_name == "Edit":
        return _apply_edit(
            current_text,
            tool_input.get("old_string", ""),
            tool_input.get("new_string", ""),
            bool(tool_input.get("replace_all", False)),
        )

    if tool_name == "MultiEdit":
        text = current_text
        for edit in tool_input.get("edits", []):
            text = _apply_edit(
                text,
                edit.get("old_string", ""),
                edit.get("new_string", ""),
                bool(edit.get("replace_all", False)),
            )
        return text

    return current_text


def parse_yaml(text: str) -> dict:
    """Parse YAML text into a dict ({} for empty/None)."""
    result = _yaml().load(StringIO(text))
    if result is None:
        return {}
    if not isinstance(result, dict):
        raise ValueError("document must be a YAML mapping")
    return dict(result)


def _journal_events(design: Path) -> list[dict]:
    """The events of the journal beside *design*; [] when it is missing or unread.

    A journal that does not read holds no stop the hook can see: the write is
    left to the other checks, as ``design_io`` reads such a journal as empty.
    """
    journal = design.with_name(design.name[: -len(DESIGN_SUFFIX)] + JOURNAL_SUFFIX)
    try:
        events = parse_yaml(journal.read_text(encoding="utf-8")).get("events")
    except Exception:  # missing, unreadable or broken: nothing to compare
        return []
    return (
        [e for e in events if isinstance(e, dict)] if isinstance(events, list) else []
    )


def evaluate(tool_name: str, tool_input: dict) -> list[str]:
    """Validate a pending write. Returns error strings (empty = allow).

    Performs the file I/O, then delegates to the pure validation library.
    """
    from insight_blueprint.validate import (
        validate_check_write,
        validate_delegation_write,
        validate_design_change,
        validate_journal_change,
        validate_precheck_write,
        validate_proposal,
        validate_runs_write,
        validate_tree,
    )

    file_path = extract_target_path(tool_input)
    if file_path is None or not is_guarded_file(file_path):
        return []
    if is_check_file(file_path):
        # Refused whatever it holds, so nothing is read or parsed.
        return validate_check_write()
    if is_precheck_file(file_path):
        return validate_precheck_write()
    if is_runs_file(file_path):
        return validate_runs_write()
    if is_delegation_file(file_path):
        # Refused as well: the hook cannot tell a scope the analyst gave from one
        # written for them.
        return validate_delegation_write()

    path = Path(file_path)
    current_text = path.read_text(encoding="utf-8") if path.exists() else None

    new_text = reconstruct_content(tool_name, tool_input, current_text or "")
    try:
        new_data = parse_yaml(new_text)
    except Exception as exc:  # any parse failure blocks the write
        return [f"invalid YAML: {exc}"]

    current_data: dict | None = None
    if current_text is not None:
        try:
            current_data = parse_yaml(current_text)
        except Exception:  # pre-existing corruption: skip the comparison
            current_data = None

    if is_journal_file(file_path):
        return validate_journal_change(new_data, current_data)
    proposed = proposal_theme_id(file_path)
    if proposed is not None:
        return validate_proposal(new_data, expected_theme_id=proposed)
    theme_id = tree_theme_id(file_path)
    if theme_id is not None:
        return validate_tree(new_data, expected_theme_id=theme_id, current=current_data)
    return validate_design_change(new_data, current_data, _journal_events(path))


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception as exc:  # malformed payload: fail open
        print(f"validate-design hook: could not read payload ({exc})", file=sys.stderr)
        return EXIT_ALLOW

    tool_name = payload.get("tool_name", "")
    tool_input = payload.get("tool_input", {}) or {}

    try:
        errors = evaluate(tool_name, tool_input)
    except Exception as exc:
        # Fail CLOSED for the guarded files: an internal error means we could not
        # validate the pending write, and letting an unvalidated one through
        # defeats the hook's only purpose (Epic 09 security review M2). For any
        # other file, fail open so a hook bug cannot brick unrelated writes.
        target = extract_target_path(tool_input)
        if is_guarded_file(target):
            print(
                f"validate-design hook: internal error validating {target}; "
                f"blocking to preserve its integrity ({exc})",
                file=sys.stderr,
            )
            return EXIT_BLOCK
        print(
            f"validate-design hook: internal error, allowing ({exc})", file=sys.stderr
        )
        return EXIT_ALLOW

    if errors:
        target = extract_target_path(tool_input) or "(unknown)"
        print(
            f"Validation failed for {target}:\n"
            + "\n".join(f"  - {e}" for e in errors),
            file=sys.stderr,
        )
        return EXIT_BLOCK

    return EXIT_ALLOW


if __name__ == "__main__":
    sys.exit(main())
