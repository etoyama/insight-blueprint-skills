"""The hook refuses every hand write of the delegation record (ADR-0086 5).

Epic 39 US-1 AC 3: what the analyst delegated is written by ``tree_io delegate``
and ``tree_io end-delegation`` only, so a scope no analyst gave cannot be put
into ``.insight/themes/{theme_id}_delegation.yaml`` by Write or Edit.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.test_validate_hook import edit, hook, run_hook, write_tool

SCOPE = {
    "gates": ["endings"],
    "until": {"kind": "rounds", "rounds": 2},
    "started_at": "2026-12-08T09:00:00+09:00",
}
RECORD = {"theme_id": "LIB", "scopes": [SCOPE]}


def _path(tmp_path: Path) -> Path:
    themes = tmp_path / ".insight" / "themes"
    themes.mkdir(parents=True, exist_ok=True)
    return themes / "LIB_delegation.yaml"


def test_the_record_is_a_guarded_file() -> None:
    assert hook.is_guarded_file("/p/.insight/themes/LIB_delegation.yaml")
    assert not hook.is_guarded_file("/p/.insight/designs/LIB_delegation.yaml")
    assert not hook.is_guarded_file("/p/themes/LIB_delegation.yaml")


@pytest.mark.parametrize(
    "written",
    [
        "/p/.insight/themes/../themes/LIB_delegation.yaml",
        "/p/.insight/Themes/LIB_delegation.yaml",
        "/p/.Insight/themes/LIB_DELEGATION.yaml",
    ],
)
def test_another_spelling_of_the_path_is_guarded_as_well(written: str) -> None:
    assert hook.is_delegation_file(written)


def test_writing_a_scope_by_hand_is_blocked(tmp_path: Path) -> None:
    """The record reads as one the command wrote, and is refused all the same."""
    result = run_hook(write_tool(_path(tmp_path), RECORD))

    assert result.returncode == 2
    assert "tree_io delegate" in result.stderr


def test_taking_the_end_off_a_scope_is_blocked(tmp_path: Path) -> None:
    path = _path(tmp_path)
    path.write_text(
        "theme_id: LIB\nscopes:\n- gates: [endings]\n"
        "  until: {kind: rounds, rounds: 2}\n"
        "  started_at: '2026-12-08T09:00:00+09:00'\n"
        "  ended_at: '2026-12-08T10:00:00+09:00'\n",
        encoding="utf-8",
    )

    result = edit(path, "  ended_at: '2026-12-08T10:00:00+09:00'\n", "")

    assert result.returncode == 2
    assert "tree_io end-delegation" in result.stderr


def test_the_message_names_every_command_that_writes_the_record(
    tmp_path: Path,
) -> None:
    path = _path(tmp_path)
    path.write_text("theme_id: LIB\nscopes: []\n", encoding="utf-8")

    result = edit(path, "scopes: []", "scopes: [1]")

    assert "tree_io judge" in result.stderr


def test_adding_a_gate_is_blocked(tmp_path: Path) -> None:
    path = _path(tmp_path)
    path.write_text("theme_id: LIB\nscopes:\n- gates: [endings]\n", encoding="utf-8")

    result = edit(path, "[endings]", "[endings, strength]")

    assert result.returncode == 2


def test_a_write_that_is_not_yaml_is_blocked(tmp_path: Path) -> None:
    result = run_hook(
        {
            "tool_name": "Write",
            "tool_input": {"file_path": str(_path(tmp_path)), "content": "{{"},
        }
    )

    assert result.returncode == 2
