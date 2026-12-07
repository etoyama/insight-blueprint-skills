"""The analysis stage is derived, never stored (ADR-0061 6, Story 35.2, US-3 AC 1).

One rule, in the order of ADR-0061: the first line that holds decides.
"""

from __future__ import annotations

import pytest

from insight_blueprint.models.analysis_stage import (
    CONCLUDES_DELEGATED_FROM,
    AnalysisStage,
    answer,
    answers_of,
    asks_analyst,
    conclusion,
    confirmation,
    marks_not_used_yet,
    not_used_yet,
    stop,
    stops,
)
from insight_blueprint.models.design import TERMINAL_STATUSES, DesignStatus
from insight_blueprint.models.journal import delegated_of
from tests._stages import (
    ANALYZING,
    ASKS_ANALYST,
    MARK,
    STOPPED,
    answer_event,
    ask_event,
    event_at,
    journal_event,
    stop_event,
)


def _of(status, events, started_at=None) -> AnalysisStage:
    """The stage of a record without the analysis mark, unless one is given."""
    return AnalysisStage.of(status, events, started_at)


class TestOrderOfTheRule:
    @pytest.mark.parametrize("status", sorted(TERMINAL_STATUSES))
    def test_a_terminal_status_is_finished_even_with_a_stop_mark(
        self, status: DesignStatus
    ) -> None:
        assert _of(status, [stop_event()]) is AnalysisStage.finished

    @pytest.mark.parametrize(
        "status", [DesignStatus.in_review, DesignStatus.revision_requested, ANALYZING]
    )
    def test_a_stop_mark_is_stopped_before_the_end(self, status: DesignStatus) -> None:
        assert _of(status, [stop_event()]) is AnalysisStage.stopped

    def test_a_stop_mark_wins_over_an_open_confirmation(self) -> None:
        stage = _of(ANALYZING, [ask_event(), stop_event()])
        assert stage is AnalysisStage.stopped

    def test_a_confirmation_without_an_answer_waits_for_the_analyst(self) -> None:
        stage = _of(ANALYZING, [ask_event()])
        assert stage is AnalysisStage.awaiting_confirmation

    def test_an_open_confirmation_wins_over_recorded_results(self) -> None:
        stage = _of(ANALYZING, [journal_event("observe"), ask_event("FP-H01-E06")])
        assert stage is AnalysisStage.awaiting_confirmation

    def test_an_answered_confirmation_runs_again(self) -> None:
        stage = _of(ANALYZING, [ask_event(), answer_event()])
        assert stage is AnalysisStage.running

    def test_one_open_confirmation_among_answered_ones_still_waits(self) -> None:
        events = [ask_event(), answer_event(), ask_event("FP-H01-E03")]
        assert _of(ANALYZING, events) is AnalysisStage.awaiting_confirmation

    @pytest.mark.parametrize(
        "kind", ["observe", "evidence", "question", "decide", "conclude", "reflect"]
    )
    def test_an_analyzing_design_with_a_result_waits_for_its_reflection(
        self, kind: str
    ) -> None:
        stage = _of(ANALYZING, [journal_event(kind)])
        assert stage is AnalysisStage.awaiting_reflection

    def test_an_analyzing_design_with_only_a_hearing_is_running(self) -> None:
        stage = _of(ANALYZING, [journal_event("hearing")])
        assert stage is AnalysisStage.running

    def test_an_analyzing_design_without_events_is_running(self) -> None:
        assert _of(ANALYZING, []) is AnalysisStage.running

    @pytest.mark.parametrize(
        "status", [DesignStatus.in_review, DesignStatus.revision_requested]
    )
    def test_a_design_before_analysis_is_before_run(self, status: DesignStatus) -> None:
        stage = _of(status, [journal_event("observe")])
        assert stage is AnalysisStage.before_run


class TestMarksCountOnlyOnTheirEvents:
    """A mark counts on the event its command writes, nowhere else (ADR-0064 8)."""

    def test_a_decide_event_that_asks_is_not_a_confirmation(self) -> None:
        event = {**answer_event(), "metadata": {ASKS_ANALYST: True}}
        stage = _of(ANALYZING, [event])
        assert stage is AnalysisStage.awaiting_reflection

    def test_a_question_event_with_a_stop_mark_does_not_stop(self) -> None:
        event = {**journal_event("question"), "metadata": {STOPPED: True}}
        stage = _of(ANALYZING, [event])
        assert stage is AnalysisStage.awaiting_reflection

    def test_an_answer_naming_another_event_leaves_the_confirmation_open(
        self,
    ) -> None:
        stage = _of(ANALYZING, [ask_event(), answer_event("FP-H01-E07")])
        assert stage is AnalysisStage.awaiting_confirmation

    def test_a_hand_edited_metadata_that_is_not_a_mapping_is_no_mark(self) -> None:
        event = {**journal_event("decide"), "metadata": "stopped"}
        stage = _of(ANALYZING, [event])
        assert stage is AnalysisStage.awaiting_reflection


def test_a_status_read_from_a_file_as_text_is_read_as_its_status() -> None:
    assert _of("analyzing", []) is AnalysisStage.running


class TestTheBuildersMakeWhatTheReadersRead:
    def test_a_built_confirmation_is_a_confirmation(self) -> None:
        assert asks_analyst(confirmation("分母を変えないと進めない"))

    def test_a_built_answer_names_its_confirmation(self) -> None:
        assert answers_of(answer("FP-H01-E01", "そのまま")) == "FP-H01-E01"

    def test_a_built_stop_stops(self) -> None:
        assert stops(stop("先に別の論点を見る"))

    def test_a_built_conclusion_names_its_judgment_and_what_it_resolves(self) -> None:
        event = conclusion("延長の試行を支持する", ["LIB-H01-E02"], "LIB-J01")

        assert event == {
            "type": "conclude",
            "content": "延長の試行を支持する",
            "metadata": {"resolves": ["LIB-H01-E02"], "delegated": "LIB-J01"},
        }
        assert delegated_of(event) == "LIB-J01"

    def test_a_built_not_used_yet_may_name_its_judgment(self) -> None:
        event = not_used_yet("分母に指摘が出た", delegated="LIB-J01")

        assert marks_not_used_yet(event)
        assert delegated_of(event) == "LIB-J01"

    def test_a_built_not_used_yet_of_the_analyst_names_no_judgment(self) -> None:
        assert "delegated" not in not_used_yet("季節の偏り")["metadata"]


def test_a_delegated_conclusion_is_written_only_while_the_reflection_is_awaited() -> (
    None
):
    # An analysis not used yet is the analyst's to decide (ADR-0089 4).
    assert CONCLUDES_DELEGATED_FROM == {AnalysisStage.awaiting_reflection}


def test_a_delegated_conclusion_is_a_result_like_any_conclusion() -> None:
    events = [
        event_at("observe", MARK),
        {**conclusion("支持する", [], "LIB-J01"), "id": "FP-H01-E02"},
    ]
    assert _of(ANALYZING, events, MARK) is AnalysisStage.awaiting_reflection


class TestOnlyEventsAfterTheMarkAreResults:
    """ADR-0061 6.4 as amended: a journal written before the run is not a result."""

    def test_reasoning_written_before_the_run_leaves_the_analysis_running(
        self,
    ) -> None:
        events = [event_at("hypothesize", "2026-11-27T09:00:00+09:00")]
        assert _of(ANALYZING, events, MARK) is AnalysisStage.running

    def test_an_observation_written_by_hand_before_the_run_is_not_a_result(
        self,
    ) -> None:
        events = [event_at("observe", "2026-11-27T09:30:00+09:00")]
        assert _of(ANALYZING, events, MARK) is AnalysisStage.running

    @pytest.mark.parametrize("kind", ["observe", "evidence", "question"])
    def test_an_event_written_after_the_mark_is_a_result(self, kind: str) -> None:
        events = [event_at(kind, "2026-11-27T11:00:00+09:00")]
        assert _of(ANALYZING, events, MARK) is AnalysisStage.awaiting_reflection

    def test_an_event_at_the_moment_of_the_mark_is_a_result(self) -> None:
        events = [event_at("observe", MARK)]
        assert _of(ANALYZING, events, MARK) is AnalysisStage.awaiting_reflection

    @pytest.mark.parametrize(
        "created_at", [None, "yesterday", "2026-11-27T11:00:00"], ids=str
    )
    def test_an_event_whose_time_cannot_be_compared_is_a_result(
        self, created_at: object
    ) -> None:
        events = [event_at("hypothesize", created_at)]
        assert _of(ANALYZING, events, MARK) is AnalysisStage.awaiting_reflection

    def test_the_mark_may_be_a_datetime(self) -> None:
        from datetime import datetime

        events = [event_at("hypothesize", "2026-11-27T09:00:00+09:00")]
        started = datetime.fromisoformat(MARK)
        assert _of(ANALYZING, events, started) is AnalysisStage.running

    def test_a_record_without_the_mark_reads_every_event(self) -> None:
        events = [event_at("hypothesize", "2026-11-27T09:00:00+09:00")]
        assert _of(ANALYZING, events, None) is AnalysisStage.awaiting_reflection

    def test_a_confirmation_before_the_mark_still_waits(self) -> None:
        events = [{**ask_event(), "created_at": "2026-11-27T09:00:00+09:00"}]
        assert _of(ANALYZING, events, MARK) is AnalysisStage.awaiting_confirmation

    def test_a_mark_that_cannot_be_read_reads_every_event(self) -> None:
        events = [event_at("hypothesize", "2026-11-27T09:00:00+09:00")]
        assert _of(ANALYZING, events, "soon") is AnalysisStage.awaiting_reflection


class TestAResultUnderReview:
    """ADR-0054: a review of the result holds the design, and the result stays on record."""

    @pytest.mark.parametrize(
        "status", [DesignStatus.in_review, DesignStatus.revision_requested]
    )
    def test_a_design_whose_result_is_under_review_waits_for_its_reflection(
        self, status: DesignStatus
    ) -> None:
        events = [event_at("observe", "2026-11-27T11:00:00+09:00")]
        assert _of(status, events, MARK) is AnalysisStage.awaiting_reflection

    def test_a_design_taken_back_without_a_result_is_before_run(self) -> None:
        events = [event_at("hearing", "2026-11-27T11:00:00+09:00")]
        assert _of(DesignStatus.in_review, events, MARK) is AnalysisStage.before_run

    def test_reasoning_written_before_the_run_is_no_result_under_review(
        self,
    ) -> None:
        events = [event_at("hypothesize", "2026-11-27T09:00:00+09:00")]
        assert _of(DesignStatus.in_review, events, MARK) is AnalysisStage.before_run
