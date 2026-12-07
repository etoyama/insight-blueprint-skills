"""The command that marks an analysis as not used yet (Story 38.3, US-3 AC 1-2).

ADR-0080 2: the reason sits in the journal of the analysis under a mark only
``design_io not-used-yet`` writes, as the reason of a stop does.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from insight_blueprint.models.analysis_stage import AnalysisStage
from skills._shared import design_io, design_journal
from tests._stages import NOT_USED_WHY, NOT_USED_YET

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def insight(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    (base / "designs").mkdir(parents=True)
    return base


def _design(insight: Path, status: str = "analyzing") -> str:
    design_id = design_io.create_design(
        theme_id="FP",
        title="Test",
        analysis_intent="exploratory",
        exploration_question="How far apart are the regions?",
        exploration_background="Nobody has measured the spread",
        methodology={"method": "describe"},
        base_dir=insight,
    )["id"]
    if status != "in_review":
        design_io.transition_status(design_id, "analyzing", insight)
    return design_id


def _with_result(insight: Path) -> str:
    design_id = _design(insight)
    design_journal.append_journal_events(
        design_id, [{"type": "observe", "content": "seen"}], insight
    )
    return design_id


def _reading(insight: Path, design_id: str):
    return design_journal.stage_reading(design_id, insight)


class TestNotUsedYet:
    def test_it_writes_the_reason_with_the_mark(self, insight: Path) -> None:
        design_id = _with_result(insight)

        event = design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

        assert event["type"] == "decide"
        assert event["content"] == NOT_USED_WHY
        assert event["metadata"] == {NOT_USED_YET: True}
        assert design_journal.journal_events(design_id, insight)[-1] == event

    def test_the_analysis_is_then_not_used_yet_with_its_reason(
        self, insight: Path
    ) -> None:
        design_id = _with_result(insight)

        design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

        reading = _reading(insight, design_id)
        assert reading.stage is AnalysisStage.not_used_yet
        assert reading.not_used_reason == NOT_USED_WHY

    def test_the_status_of_the_design_does_not_change(self, insight: Path) -> None:
        design_id = _with_result(insight)

        design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

        assert design_io.load_design(design_id, insight)["status"] == "analyzing"

    @pytest.mark.parametrize("reason", ["", "   ", None])
    def test_a_mark_without_a_reason_is_refused(
        self, insight: Path, reason: str | None
    ) -> None:
        design_id = _with_result(insight)

        with pytest.raises(ValueError, match="empty"):
            design_journal.not_used_yet(design_id, reason, insight)
        assert _reading(insight, design_id).stage is AnalysisStage.awaiting_reflection

    def test_an_analysis_without_a_result_is_refused(self, insight: Path) -> None:
        design_id = _design(insight)

        with pytest.raises(ValueError, match="running"):
            design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)
        assert design_journal.journal_events(design_id, insight) == []

    def test_a_design_not_handed_over_is_refused(self, insight: Path) -> None:
        design_id = _design(insight, "in_review")

        with pytest.raises(ValueError, match="before_run"):
            design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

    def test_a_finished_analysis_is_refused(self, insight: Path) -> None:
        design_id = _with_result(insight)
        design_io.transition_status(design_id, "explored", insight)

        with pytest.raises(ValueError, match="finished"):
            design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

    def test_a_stopped_analysis_is_refused(self, insight: Path) -> None:
        design_id = _design(insight)
        design_journal.stop_analysis(design_id, "x", insight)

        with pytest.raises(ValueError, match="stopped"):
            design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

    def test_marking_again_keeps_the_stage_and_takes_the_later_reason(
        self, insight: Path
    ) -> None:
        """A confirmation sent twice ends where one does."""
        design_id = _with_result(insight)
        design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

        design_journal.not_used_yet(design_id, "別の理由", insight)

        reading = _reading(insight, design_id)
        assert reading.stage is AnalysisStage.not_used_yet
        assert reading.not_used_reason == "別の理由"

    def test_a_missing_design_is_refused(self, insight: Path) -> None:
        with pytest.raises(ValueError, match="not found"):
            design_journal.not_used_yet("FP-H99", NOT_USED_WHY, insight)


class TestAResultIsAddedLater:
    """US-3 AC 2: the analysis can be looked into further."""

    def test_it_takes_a_result_and_waits_for_its_reflection_again(
        self, insight: Path
    ) -> None:
        design_id = _with_result(insight)
        design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

        design_journal.append_journal_events(
            design_id, [{"type": "observe", "content": "季節ごとに数えた"}], insight
        )

        reading = _reading(insight, design_id)
        assert reading.stage is AnalysisStage.awaiting_reflection
        assert reading.not_used_reason is None

    def test_it_is_not_stopped(self, insight: Path) -> None:
        """A result is on record, so the analysis ends by a reflection (ADR-0064)."""
        design_id = _with_result(insight)
        design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

        with pytest.raises(ValueError, match="not_used_yet"):
            design_journal.stop_analysis(design_id, "x", insight)

    def test_a_reflection_run_alone_ends_it(self, insight: Path) -> None:
        design_id = _with_result(insight)
        design_journal.not_used_yet(design_id, NOT_USED_WHY, insight)

        design_io.transition_status(design_id, "explored", insight)

        assert _reading(insight, design_id).stage is AnalysisStage.finished


class TestOnlyTheCommandWritesTheMark:
    def test_appending_an_event_with_the_mark_is_refused(self, insight: Path) -> None:
        design_id = _with_result(insight)
        before = design_journal.journal_events(design_id, insight)

        with pytest.raises(ValueError, match="not-used-yet"):
            design_journal.append_journal_event(
                design_id,
                {"type": "decide", "content": "x", "metadata": {NOT_USED_YET: True}},
                insight,
            )
        assert design_journal.journal_events(design_id, insight) == before

    def test_a_result_with_the_mark_is_refused(self, insight: Path) -> None:
        design_id = _with_result(insight)

        with pytest.raises(ValueError, match=NOT_USED_YET):
            design_journal.append_journal_events(
                design_id,
                [{"type": "decide", "content": "x", "metadata": {NOT_USED_YET: True}}],
                insight,
            )


def _cli(*args: str, payload: dict | None = None):
    return subprocess.run(
        [sys.executable, "-m", "skills._shared.design_io", *args],
        input=json.dumps(payload) if payload is not None else "",
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )


class TestCommandLine:
    def test_the_command_marks_and_the_stage_reports_the_reason(
        self, insight: Path
    ) -> None:
        design_id = _with_result(insight)
        where = ("--base-dir", str(insight), "--id", design_id)

        marked = _cli("not-used-yet", *where, payload={"content": NOT_USED_WHY})
        assert marked.returncode == 0, marked.stderr
        assert json.loads(marked.stdout)["metadata"] == {NOT_USED_YET: True}

        stage = _cli("stage", *where)
        assert stage.returncode == 0, stage.stderr
        report = json.loads(stage.stdout)
        assert report["stage"] == "not_used_yet"
        assert report["not_used_reason"] == NOT_USED_WHY
        assert report["stop_reason"] is None

    def test_the_stage_of_any_other_analysis_reports_no_reason(
        self, insight: Path
    ) -> None:
        design_id = _with_result(insight)

        report = design_journal.stage_report(design_id, insight)

        assert report["not_used_reason"] is None
