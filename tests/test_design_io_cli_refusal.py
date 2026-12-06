"""A refused command says why in one line, with no traceback (#318, #259).

The dialogue agent may show stderr to the analyst as it is (``/analysis-reflection``
Step 2), and an analyst who typed the CLI cannot tell a refusal from a crash in a
traceback. An unexpected error still raises, so a bug is not mistaken for a refusal.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from skills._shared import design_io

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def insight(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    (base / "designs").mkdir(parents=True)
    return base


def _run(insight: Path, *argv: str, payload: dict | None = None):
    return subprocess.run(
        [sys.executable, "-m", "skills._shared.design_io", *argv]
        + ["--base-dir", str(insight)],
        input=json.dumps(payload) if payload is not None else "",
        capture_output=True,
        text=True,
        cwd=REPO,
    )


def _refused_in_one_line(res: subprocess.CompletedProcess) -> str:
    assert res.returncode == 1, res.stderr
    assert "Traceback" not in res.stderr
    assert res.stdout == ""
    lines = res.stderr.strip().splitlines()
    assert lines[0].startswith("design_io: "), res.stderr
    return res.stderr


def test_a_missing_design_is_refused_in_one_line(insight: Path) -> None:
    res = _run(insight, "transition", "--id", "FP-H99", "--target", "analyzing")

    assert "FP-H99" in _refused_in_one_line(res)


def test_a_payload_the_design_refuses_is_refused_without_a_traceback(
    insight: Path,
) -> None:
    res = _run(insight, "create", payload={"theme_id": "FP"})

    _refused_in_one_line(res)


def test_a_payload_that_is_not_json_is_refused_without_a_traceback(
    insight: Path,
) -> None:
    res = subprocess.run(
        [sys.executable, "-m", "skills._shared.design_io", "create"]
        + ["--base-dir", str(insight)],
        input="{not json",
        capture_output=True,
        text=True,
        cwd=REPO,
    )

    _refused_in_one_line(res)


def test_an_unexpected_error_still_raises(
    insight: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object) -> dict:
        raise RuntimeError("a bug")

    monkeypatch.setitem(design_io._COMMANDS, "list", (broken, False))

    with pytest.raises(RuntimeError, match="a bug"):
        design_io._main(["list", "--base-dir", str(insight)])
