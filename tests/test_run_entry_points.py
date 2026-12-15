"""The entry points the later Stories of Epic 41 fill; each returns nothing for now."""

from __future__ import annotations

from insight_blueprint.models.design import AnalysisDesign
from skills._shared.invariants import evaluate
from skills._shared.scan import scan_run


def test_evaluate_finds_no_result_yet() -> None:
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
    assert evaluate(design, None, "", None) == []


def test_scan_run_finds_nothing_yet() -> None:
    assert scan_run(None, "", None) == []
