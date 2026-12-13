"""The record of a precheck is written only by ``design_io probe`` and ``design_io self-check`` (Epic 40, ADR-0094 6).

Rule 9: every Write, Edit and MultiEdit to ``.insight/designs/*_precheck.yaml``
is refused by the hook, and the message names both commands that write it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.test_validate_hook import edit, hook, run_hook


def _path(tmp_path: Path) -> Path:
    designs = tmp_path / ".insight" / "designs"
    designs.mkdir(parents=True, exist_ok=True)
    return designs / "FP-H01_precheck.yaml"


def test_the_record_is_a_guarded_file() -> None:
    assert hook.is_guarded_file("/p/.insight/designs/FP-H01_precheck.yaml")
    assert not hook.is_guarded_file("/p/.insight/notes/FP-H01_precheck.yaml")
    assert not hook.is_guarded_file("/p/designs/FP-H01_precheck.yaml")


def test_the_record_of_a_check_is_not_taken_for_it() -> None:
    assert not hook.is_check_file("/p/.insight/designs/FP-H01_precheck.yaml")
    assert not hook.is_precheck_file("/p/.insight/designs/FP-H01_check.yaml")


@pytest.mark.parametrize(
    "written",
    [
        "/p/.insight/designs/../designs/FP-H01_precheck.yaml",
        "/p/.insight/Designs/FP-H01_precheck.yaml",
        "/p/.Insight/designs/FP-H01_PRECHECK.yaml",
    ],
)
def test_another_spelling_of_the_path_is_guarded_as_well(written: str) -> None:
    assert hook.is_precheck_file(written)


def test_a_link_to_the_record_is_guarded(tmp_path: Path) -> None:
    link = tmp_path / "elsewhere.yaml"
    link.symlink_to(_path(tmp_path))
    assert hook.is_precheck_file(str(link))


def test_writing_a_record_by_hand_is_blocked_and_names_the_command(
    tmp_path: Path,
) -> None:
    result = run_hook(
        {
            "tool_name": "Write",
            "tool_input": {
                "file_path": str(_path(tmp_path)),
                "content": "design_id: FP-H01\n",
            },
        }
    )
    assert result.returncode == 2
    assert "design_io probe" in result.stderr
    assert "design_io self-check" in result.stderr


def test_editing_a_record_is_blocked(tmp_path: Path) -> None:
    path = _path(tmp_path)
    path.write_text("design_id: FP-H01\nrows: 0\n", encoding="utf-8")
    result = edit(path, "rows: 0", "rows: 9")
    assert result.returncode == 2
    assert "design_io probe" in result.stderr
    assert "design_io self-check" in result.stderr


def test_an_edit_that_changes_nothing_is_blocked_too(tmp_path: Path) -> None:
    path = _path(tmp_path)
    path.write_text("design_id: FP-H01\n", encoding="utf-8")
    assert edit(path, "FP-H01", "FP-H01").returncode == 2


def test_a_multi_edit_is_blocked(tmp_path: Path) -> None:
    path = _path(tmp_path)
    path.write_text("design_id: FP-H01\nrows: 0\n", encoding="utf-8")
    result = run_hook(
        {
            "tool_name": "MultiEdit",
            "tool_input": {
                "file_path": str(path),
                "edits": [{"old_string": "rows: 0", "new_string": "rows: 9"}],
            },
        }
    )
    assert result.returncode == 2


def test_an_internal_error_blocks_the_write(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.test_validate_hook import TestFailClosed

    run = TestFailClosed()._run_main_with_broken_evaluate
    assert run(monkeypatch, str(_path(tmp_path))) == 2
