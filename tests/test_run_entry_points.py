"""The entry points the later Stories of Epic 41 fill; each returns nothing for now."""

from __future__ import annotations

from insight_blueprint.models.design import AnalysisDesign
from skills._shared.invariants import evaluate


def test_evaluate_reads_the_verdict_and_then_the_code() -> None:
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
    assert [r.layer.value for r in results] == ["A"] * 6 + ["B"] * 5
    # Without a verdict, no invariant of the verdict can be checked.
    assert {r.outcome.value for r in results if r.layer.value == "A"} == {
        "not_checkable"
    }


def test_scan_run_of_nothing_counts_zero_of_each_kind() -> None:
    # Story 41.8 filled it: tests/test_scan.py holds the rest.
    assert [c.count for c in scan_run(None, "", None)] == [0, 0, 0, 0]

    assert evaluate(design, None, "", None) == []
