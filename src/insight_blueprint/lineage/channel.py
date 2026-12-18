"""How the run command and the notebook subprocess pass values (Epic 41, ADR-0100).

``design_io run`` makes a temporary directory, names it in ``INSIGHT_RUN_DIR``
and starts the notebook. The command writes what the design declares into it;
the notebook writes what it captured. Neither side reaches into the other's
process, so a notebook that is run by hand finds no directory and does nothing.

Stdlib and ``models`` only: the command imports this module in the plugin
environment, which has no pandas.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from insight_blueprint.models.design import DataScope
from insight_blueprint.models.run import RunCapture

RUN_DIR_ENV = "INSIGHT_RUN_DIR"
DECLARED_FILE = "declared.json"  # command -> notebook
CAPTURE_FILE = "capture.json"  # notebook -> command


def _run_dir() -> Path | None:
    where = os.environ.get(RUN_DIR_ENV)
    return Path(where) if where else None


def declared_scope() -> DataScope | None:
    """The data_scope the command handed in.

    None when the notebook is not run by the command, or the design has none.
    """
    run_dir = _run_dir()
    if run_dir is None:
        return None
    try:
        declared = json.loads((run_dir / DECLARED_FILE).read_text(encoding="utf-8"))
        scope = declared.get("data_scope") if isinstance(declared, dict) else None
        return None if scope is None else DataScope.model_validate(scope)
    # A ValidationError is a ValueError.
    except (OSError, ValueError):
        return None


def hand_over(capture: RunCapture) -> bool:
    """Write *capture* for the command; False when the notebook is not run by it."""
    run_dir = _run_dir()
    if run_dir is None:
        return False
    (run_dir / CAPTURE_FILE).write_text(capture.model_dump_json(), encoding="utf-8")
    return True


def write_declared(run_dir: Path, data_scope: DataScope | None) -> None:
    scope = None if data_scope is None else data_scope.model_dump(mode="json")
    declared = {"data_scope": scope}
    (run_dir / DECLARED_FILE).write_text(
        json.dumps(declared, ensure_ascii=False), encoding="utf-8"
    )


def read_capture(run_dir: Path) -> RunCapture | None:
    """What the notebook handed over.

    None when it handed nothing, or what it wrote is not a capture (bad JSON,
    a wrong shape or a label the record refuses): the notebook is code that
    may fail halfway, so the command takes only what validates.
    """
    try:
        text = (run_dir / CAPTURE_FILE).read_text(encoding="utf-8")
        return RunCapture.model_validate_json(text)
    except (OSError, ValueError):
        return None
