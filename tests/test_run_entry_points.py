"""The entry points the later Stories of Epic 41 fill; tests/test_scan.py holds the scan."""

from __future__ import annotations

from insight_blueprint.models.design import AnalysisDesign
from skills._shared.invariants import evaluate


def test_evaluate_reads_the_verdict_the_code_the_steps_and_the_material() -> None:
    design = AnalysisDesign.model_validate(
        {
            "id": "LIB-H01",
            "title": "t",
            "exploration_question": "q",
            "exploration_background": "b",
            "analysis_intent": "exploratory",
            "status": "analyzing",
            "metrics": [{"target": "m"}],
            "updated_at": "2026-11-28T10:00:00+09:00",
            "analysis_started_at": "2026-11-28T10:00:00+09:00",
        }
    )
    results = evaluate(design, None, "", None)
    assert [r.layer.value for r in results] == ["A"] * 6 + ["B"] * 8 + ["E"] * 3
    # Without a verdict, no invariant of the verdict can be checked; without a
    # closing call, none of the step records.
    assert {r.outcome.value for r in results if r.layer.value in "AE"} == {
        "not_checkable"
    }
    from_the_steps = {"step_chain", "rows_grow_when_declared", "join_expectation"}
    assert {r.outcome.value for r in results if r.kind in from_the_steps} == {
        "not_checkable"
    }
