"""An analysis not used yet: its mark, its stage and its reason (Story 38.3, US-3 AC 1-3).

ADR-0080: the mark sits in the journal of the analysis, the stage holds while
the mark is later than the last result, and the walk and the progress of a
question count the stage apart.
"""

from __future__ import annotations

import pytest

from insight_blueprint.models.analysis_stage import (
    NOT_USED_FROM,
    OFF_THE_WALK,
    RECORDS_FROM,
    SETTLED,
    STOPS_FROM,
    AnalysisStage,
    StageReading,
    marks_not_used_yet,
    not_used_yet,
)
from insight_blueprint.models.design import TERMINAL_STATUSES, DesignStatus
from insight_blueprint.models.tree import Progress
from tests._stages import (
    ANALYZING,
    MARK,
    NOT_USED_WHY,
    NOT_USED_YET,
    ask_event,
    event_at,
    journal_event,
    not_used_event,
    stop_event,
)

RESULT = journal_event("observe")
LATER = "2026-11-27T11:00:00+09:00"


def _of(status, events, started_at=None) -> AnalysisStage:
    return AnalysisStage.of(status, events, started_at)


class TestTheMark:
    def test_a_built_mark_is_read_as_not_used_yet(self) -> None:
        assert marks_not_used_yet(not_used_yet(NOT_USED_WHY))

    def test_a_built_mark_holds_the_reason_as_its_content(self) -> None:
        assert not_used_yet(NOT_USED_WHY)["content"] == NOT_USED_WHY

    def test_the_mark_counts_only_on_a_decide_event(self) -> None:
        event = {**not_used_event(), "type": "question"}
        assert not marks_not_used_yet(event)

    def test_an_event_without_the_mark_is_not_one(self) -> None:
        assert not marks_not_used_yet(journal_event("decide"))


class TestTheStage:
    """US-3 AC 2: the mark later than the last result makes the stage."""

    def test_a_mark_after_the_last_result_is_not_used_yet(self) -> None:
        assert _of(ANALYZING, [RESULT, not_used_event()]) is AnalysisStage.not_used_yet

    def test_a_result_added_after_the_mark_waits_for_its_reflection_again(
        self,
    ) -> None:
        events = [RESULT, not_used_event(), journal_event("observe", "FP-H01-E09")]
        assert _of(ANALYZING, events) is AnalysisStage.awaiting_reflection

    def test_a_second_mark_after_the_added_result_is_not_used_yet_again(self) -> None:
        events = [
            RESULT,
            not_used_event(),
            journal_event("observe", "FP-H01-E09"),
            not_used_event("FP-H01-E10"),
        ]
        assert _of(ANALYZING, events) is AnalysisStage.not_used_yet

    def test_a_mark_without_a_result_leaves_the_analysis_running(self) -> None:
        """The mark itself is no result: there is nothing to set aside."""
        assert _of(ANALYZING, [not_used_event()]) is AnalysisStage.running

    def test_a_result_written_before_the_run_is_not_one_the_mark_follows(
        self,
    ) -> None:
        events = [event_at("observe", "2026-11-27T09:00:00+09:00"), not_used_event()]
        assert _of(ANALYZING, events, MARK) is AnalysisStage.running

    @pytest.mark.parametrize("status", sorted(TERMINAL_STATUSES))
    def test_a_terminal_status_is_finished_whatever_the_mark(
        self, status: DesignStatus
    ) -> None:
        assert _of(status, [RESULT, not_used_event()]) is AnalysisStage.finished

    def test_an_open_confirmation_wins_over_the_mark(self) -> None:
        events = [RESULT, not_used_event(), ask_event("FP-H01-E09")]
        assert _of(ANALYZING, events) is AnalysisStage.awaiting_confirmation

    def test_a_stop_wins_over_the_mark(self) -> None:
        events = [RESULT, not_used_event(), stop_event()]
        assert _of(ANALYZING, events) is AnalysisStage.stopped

    def test_a_result_under_review_stays_not_used_yet(self) -> None:
        events = [event_at("observe", LATER), not_used_event()]
        stage = _of(DesignStatus.in_review, events, MARK)
        assert stage is AnalysisStage.not_used_yet


class TestTheReading:
    """US-3 AC 1 and 4: every reader takes the reason from the one reading."""

    def test_it_holds_the_reason(self) -> None:
        reading = StageReading.of(ANALYZING, [RESULT, not_used_event()], None)
        assert reading.not_used_reason == NOT_USED_WHY
        assert reading.stop_reason is None

    def test_the_reason_is_the_one_of_the_last_mark(self) -> None:
        events = [RESULT, not_used_event(), not_used_event("FP-H01-E09", "別の理由")]
        assert StageReading.of(ANALYZING, events, None).not_used_reason == "別の理由"

    def test_a_reason_written_as_a_number_is_read_as_text(self) -> None:
        events = [RESULT, not_used_event(content=34.6)]
        assert StageReading.of(ANALYZING, events, None).not_used_reason == "34.6"

    @pytest.mark.parametrize(
        ("status", "events"),
        [
            (ANALYZING, [RESULT, not_used_event(), journal_event("observe", "E9")]),
            (DesignStatus.explored, [RESULT, not_used_event()]),
            (ANALYZING, [RESULT, not_used_event(), stop_event()]),
            (ANALYZING, [RESULT]),
        ],
        ids=["result_added", "finished", "stopped", "never_marked"],
    )
    def test_any_other_stage_has_no_reason(
        self, status: DesignStatus, events: list[dict]
    ) -> None:
        assert StageReading.of(status, events, None).not_used_reason is None

    def test_the_reason_written_when_delegated_holds_the_judgment(self) -> None:
        """Epic 39 US-3 AC 2: a reader says who set the result aside from the mark."""
        marked = not_used_event()
        marked["metadata"] = {**marked["metadata"], "delegated": "FP-J01"}
        reading = StageReading.of(ANALYZING, [RESULT, marked], None)
        assert reading.not_used_delegated == "FP-J01"

    def test_the_mark_is_the_one_of_the_last_reason(self) -> None:
        marked = not_used_event()
        marked["metadata"] = {**marked["metadata"], "delegated": "FP-J01"}
        events = [RESULT, marked, not_used_event("FP-H01-E09", "別の理由")]
        reading = StageReading.of(ANALYZING, events, None)
        assert reading.not_used_reason == "別の理由"
        assert reading.not_used_delegated is None

    def test_a_reason_the_analyst_wrote_holds_no_judgment(self) -> None:
        reading = StageReading.of(ANALYZING, [RESULT, not_used_event()], None)
        assert reading.not_used_delegated is None

    def test_it_takes_a_result_while_the_design_is_analyzing(self) -> None:
        reading = StageReading.of(ANALYZING, [RESULT, not_used_event()], None)
        assert reading.takes_a_result is True

    def test_it_takes_none_while_a_review_holds_the_design(self) -> None:
        events = [event_at("observe", LATER), not_used_event()]
        reading = StageReading.of(DesignStatus.in_review, events, MARK)
        assert reading.takes_a_result is False


class TestWhereTheStageCounts:
    """US-3 AC 3: off the walk, and not over. Two sets, not one."""

    def test_the_mark_is_written_from_a_result_waiting_or_already_set_aside(
        self,
    ) -> None:
        assert NOT_USED_FROM == {
            AnalysisStage.awaiting_reflection,
            AnalysisStage.not_used_yet,
        }

    def test_a_result_is_recorded_on_it(self) -> None:
        assert AnalysisStage.not_used_yet in RECORDS_FROM

    def test_it_is_not_over(self) -> None:
        assert AnalysisStage.not_used_yet not in SETTLED

    def test_it_is_not_stopped_from(self) -> None:
        assert AnalysisStage.not_used_yet not in STOPS_FROM

    def test_the_walk_waits_for_neither_it_nor_an_analysis_that_is_over(self) -> None:
        assert OFF_THE_WALK == SETTLED | {AnalysisStage.not_used_yet}

    def test_a_question_whose_only_analysis_is_not_used_yet_is_not_analyzed(
        self,
    ) -> None:
        assert Progress.of([AnalysisStage.not_used_yet]) is Progress.investigating

    def test_a_question_with_a_finished_analysis_beside_it_is_not_analyzed(
        self,
    ) -> None:
        stages = [AnalysisStage.finished, AnalysisStage.not_used_yet]
        assert Progress.of(stages) is Progress.investigating

    def test_the_mark_is_one_of_the_marks_the_hook_keeps(self) -> None:
        assert NOT_USED_YET == "not_used_yet"
