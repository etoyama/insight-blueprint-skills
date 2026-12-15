"""How the command and the notebook subprocess pass values (Epic 41, Story 41.1)."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

from insight_blueprint.lineage import channel
from insight_blueprint.lineage.channel import (
    CAPTURE_FILE,
    DECLARED_FILE,
    RUN_DIR_ENV,
    declared_scope,
    hand_over,
    read_capture,
    write_declared,
)
from insight_blueprint.models.design import DataScope
from insight_blueprint.models.run import (
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    RunCapture,
)

CAPTURE = RunCapture(
    declared=[
        InvariantResult(
            layer=InvariantLayer.C,
            kind="grain_unique",
            label="user_id",
            outcome=InvariantOutcome.broken,
            observed={"duplicated": 2},
        )
    ],
    raw_rows=10,
)

SCOPE = DataScope(
    population="all rows", grain="one row per unit", denominator="rows with a value"
)


@pytest.fixture
def run_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv(RUN_DIR_ENV, str(tmp_path))
    return tmp_path


def test_the_scope_the_command_declared_reaches_the_notebook(run_dir: Path) -> None:
    write_declared(run_dir, SCOPE)
    assert declared_scope() == SCOPE
    assert json.loads((run_dir / DECLARED_FILE).read_text()) == {
        "data_scope": SCOPE.model_dump(mode="json")
    }


def test_a_scope_that_is_not_one_declares_none(run_dir: Path) -> None:
    (run_dir / DECLARED_FILE).write_text('{"data_scope": {"population": "all"}}')
    assert declared_scope() is None


def test_a_design_without_a_scope_declares_none(run_dir: Path) -> None:
    write_declared(run_dir, None)
    assert declared_scope() is None


def test_what_the_notebook_hands_over_reaches_the_command(run_dir: Path) -> None:
    assert hand_over(CAPTURE) is True
    assert read_capture(run_dir) == CAPTURE


def test_without_the_env_the_notebook_side_does_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(RUN_DIR_ENV, raising=False)
    assert declared_scope() is None
    assert hand_over(CAPTURE) is False


def test_a_run_dir_without_declared_file_declares_none(run_dir: Path) -> None:
    assert declared_scope() is None


def test_no_capture_reads_as_none(tmp_path: Path) -> None:
    assert read_capture(tmp_path) is None


@pytest.mark.parametrize(
    "written",
    [
        "{not json",
        "[]",
        '{"steps": "no"}',
        '{"unknown": 1}',
        '{"declared": [{"layer": "C", "kind": "k", "label": "a b", "outcome": "held"}]}',
    ],
)
def test_what_is_not_a_capture_reads_as_none(tmp_path: Path, written: str) -> None:
    (tmp_path / CAPTURE_FILE).write_text(written, encoding="utf-8")
    assert read_capture(tmp_path) is None


def test_a_capture_that_is_not_utf8_reads_as_none(tmp_path: Path) -> None:
    (tmp_path / CAPTURE_FILE).write_bytes(b"\xff\xfe")
    assert read_capture(tmp_path) is None


def test_the_module_imports_without_pandas() -> None:
    tree = ast.parse(Path(channel.__file__).read_text(encoding="utf-8"))
    imported = {
        (node.module or "").split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    } | {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert not imported & {"pandas", "numpy"}
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; sys.modules['pandas'] = None; "
            "import insight_blueprint.lineage.channel",
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
