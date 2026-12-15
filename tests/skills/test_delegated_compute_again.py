"""A delegated compute again waits while a run before a fix is kept (ADR-0103 6).

With the real ``uv run``: a join breaks, the execution agent makes it a
counted join (F1) and the run reads as fixed, and the check then finds a
difference of another item. Computing again would take the notebook back to
the run before the fix, so on a delegated judgment the design is set aside
instead, and the notebook stays as fixed. Skipped without the ``notebook``
extra (pandas), as the other runs of a real notebook are.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("pandas")

from insight_blueprint.models.analysis_stage import AnalysisStage  # noqa: E402
from insight_blueprint.models.check import (  # noqa: E402
    CODE_SUBJECTS,
    required_subjects,
)
from skills._shared import (  # noqa: E402
    design_check,
    design_io,
    design_journal,
    design_run,
)
from tests.integration.test_design_run import (  # noqa: E402
    _COUNTED,
    _UNCHECKED,
    _fix_notebook,
)
from tests.tree_io._support import _judged  # noqa: E402

DESIGN_ID = "LIB-H01"


def _notebook(join: str) -> str:
    # The design of LIB-H01 names its primary metric Y.
    return (
        _fix_notebook(join).replace("SAMPLE", DESIGN_ID).replace('"mean_diff"', '"Y"')
    )


def _run(base: Path, join: str) -> dict:
    path = base / "notebooks" / f"{DESIGN_ID}.py"
    path.write_text(_notebook(join), encoding="utf-8")
    return design_run.run_notebook(DESIGN_ID, base)


def _checked(base: Path, **differs: dict) -> dict:
    reading = design_check.check_reading(DESIGN_ID, base)
    judges = design_io.load_design(DESIGN_ID, base)["analysis_intent"] != (
        "exploratory"
    )
    items = [
        {"subject": s.value, "result": "agrees"}
        for s in required_subjects(judges)
        if s not in CODE_SUBJECTS
    ]
    for item in items:
        item |= differs.get(item["subject"], {})
    payload = {
        "checked_by": "check_agent",
        "verdict_digest": reading.verdict_digest,
        "design_digest": reading.design_digest,
        "notebook_digest": reading.notebook_digest,
        "items": items,
    }
    return design_check.reading_json(
        design_check.record_check(DESIGN_ID, payload, base)
    )


def test_a_fixed_run_kept_as_a_base_is_set_aside_and_the_notebook_stays_fixed(
    awaiting: Path,
) -> None:
    assert _run(awaiting, _UNCHECKED)["standing"] == "broken"
    fixed = _run(awaiting, _COUNTED)
    assert (fixed["standing"], fixed["diff_from_base"]) == ("fixed", ["F1"])

    grain = {"result": "differs", "note": "1行が1会員でない", "cell": "data_prep"}
    checked = _checked(awaiting, grain=grain)
    # The case is a field of the output: no judgment of the words of a note.
    assert checked["has_base_run"] is True
    assert [d["subject"] for d in checked["differences"]] == ["grain"]

    # delegation.md, How an analysis ends: with has_base_run true, set it aside
    # with the line of each difference as the reason.
    reason = "".join(d["line"] for d in checked["differences"])
    judgment_id = _judged(awaiting, "endings", [DESIGN_ID])
    design_io.not_used_yet(DESIGN_ID, reason, awaiting, delegated=judgment_id)

    assert (
        design_journal.stage_reading(DESIGN_ID, awaiting).stage
        is AnalysisStage.not_used_yet
    )
    notebook = awaiting / "notebooks" / f"{DESIGN_ID}.py"
    assert notebook.read_text(encoding="utf-8") == _notebook(_COUNTED)
    log = design_run.load_runs(DESIGN_ID, awaiting)
    assert log is not None
    assert design_run.base_run_now(log) is not None


def test_a_fixed_run_kept_as_a_base_with_no_difference_concludes(
    awaiting: Path,
) -> None:
    """A run before a fix kept stops only a compute again, never a conclusion."""
    _run(awaiting, _UNCHECKED)
    _run(awaiting, _COUNTED)

    checked = _checked(awaiting)
    assert (checked["has_base_run"], checked["differences"]) == (True, [])

    judgment_id = _judged(awaiting, "endings", [DESIGN_ID])
    event = design_io.conclude_delegated(
        DESIGN_ID, "Y は上がった", delegated=judgment_id, base_dir=awaiting
    )

    assert event["metadata"]["delegated"] == judgment_id
