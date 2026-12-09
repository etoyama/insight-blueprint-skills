"""The analysis stage of a design: derived from its status and journal, never stored.

ADR-0061 6 fixes the order of the rule, and this module is the one place that
applies it. A reader that shows how far an analysis went calls
``AnalysisStage.of`` instead of reading statuses and events itself.

The marks of a confirmation, of its answer, of a stop and of a result not used
yet are written only by the commands ADR-0064 8 and ADR-0080 2 name, from the
events built here. A mark counts only on the kind of
event its builder makes, so reading and writing a mark sit side by side.
The mark of a delegated judgment (ADR-0086 5) decides no stage: it is built
here beside the others and read with ``journal.delegated_of``.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import NamedTuple

from insight_blueprint.models.design import TERMINAL_STATUSES, DesignStatus
from insight_blueprint.models.journal import (
    CONCLUDE,
    DECIDE,
    HEARING,
    JOURNAL_MARKS,
    QUESTION,
    delegated_of,
)

_ASKS_ANALYST, _ANSWERS, _STOPPED, _NOT_USED_YET, _DELEGATED = JOURNAL_MARKS


def confirmation(content: str) -> dict:
    """The fields of a confirmation the analysis asks of the analyst."""
    return {"type": QUESTION, "content": content, "metadata": {_ASKS_ANALYST: True}}


def answer(question_id: str, content: str) -> dict:
    """The fields of the analyst's answer to the confirmation *question_id*."""
    return {"type": DECIDE, "content": content, "metadata": {_ANSWERS: question_id}}


def stop(reason: str) -> dict:
    """The fields of the reason the analysis was stopped."""
    return {"type": DECIDE, "content": reason, "metadata": {_STOPPED: True}}


def not_used_yet(reason: str, delegated: str | None = None) -> dict:
    """The fields of the reason the result of the analysis is not used yet.

    *delegated* is the id of the judgment that set it aside for the analyst
    (ADR-0089 3); None when the analyst chose.
    """
    metadata: dict = {_NOT_USED_YET: True}
    if delegated is not None:
        metadata[_DELEGATED] = delegated
    return {"type": DECIDE, "content": reason, "metadata": metadata}


def conclusion(content: str, resolves: list[str], judgment_id: str) -> dict:
    """The fields of a conclusion the delegated judgment *judgment_id* came to.

    *resolves* names the questions of the journal the conclusion settles.
    """
    return {
        "type": CONCLUDE,
        "content": content,
        "metadata": {"resolves": list(resolves), _DELEGATED: judgment_id},
    }


def _metadata(event: dict) -> dict:
    metadata = event.get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def asks_analyst(event: dict) -> bool:
    """Whether *event* is a confirmation the analysis asks of the analyst."""
    return event.get("type") == QUESTION and _metadata(event).get(_ASKS_ANALYST) is True


def answers_of(event: dict) -> str | None:
    """The id of the confirmation *event* answers, or None if it answers none."""
    if event.get("type") != DECIDE:
        return None
    answered = _metadata(event).get(_ANSWERS)
    return answered if isinstance(answered, str) else None


def stops(event: dict) -> bool:
    """Whether *event* is the reason the analysis was stopped."""
    return event.get("type") == DECIDE and _metadata(event).get(_STOPPED) is True


def marks_not_used_yet(event: dict) -> bool:
    """Whether *event* is the reason the result of the analysis is not used yet."""
    return event.get("type") == DECIDE and _metadata(event).get(_NOT_USED_YET) is True


def answered_confirmation_ids(events: Iterable[dict]) -> set[str]:
    """The ids of the confirmations among *events* that an answer names.

    An answer that names an event which is not a confirmation settles nothing.
    """
    events = list(events)
    named = {answers_of(e) for e in events} - {None}
    return {str(e.get("id")) for e in events if asks_analyst(e)} & named


def open_confirmations(events: Iterable[dict]) -> list[dict]:
    """The confirmations among *events* that no answer names yet, in order."""
    events = list(events)
    answered = answered_confirmation_ids(events)
    return [e for e in events if asks_analyst(e) and e.get("id") not in answered]


def _records_a_result(event: dict, started_at: datetime | None) -> bool:
    """Whether *event* is a result of the run that began at *started_at*.

    A hearing, a confirmation, its answer, the reason of a stop and the reason
    a result is not used yet are not results. Nor is an event written before the analysis mark: /analysis-journal may record reasoning
    before the run (ADR-0061 6.4 as amended). An event whose time cannot be
    compared with the mark counts, as every event did before the amendment.
    """
    if event.get("type") == HEARING:
        return False
    if asks_analyst(event) or answers_of(event) or stops(event):
        return False
    if marks_not_used_yet(event):
        return False
    if started_at is None:
        return True
    try:
        return _moment(event.get("created_at")) >= started_at
    except (TypeError, ValueError):
        return True


def records_a_result(events: Iterable[dict], started_at: datetime | str | None) -> bool:
    """Whether *events* hold a result of the run that began at *started_at*.

    The status of the design is not read: a result stays on record while a
    review of it holds the design (ADR-0054).
    """
    start = _mark(started_at)
    return any(_records_a_result(e, start) for e in events)


def _not_used_event(
    events: Iterable[dict], started_at: datetime | str | None
) -> dict | None:
    """The event that set the last result among *events* aside; None if none did.

    The journal is read in its order: a mark sets aside the results before it,
    and a result written after the mark is not set aside (ADR-0080 3). A mark
    with no result before it sets nothing aside.
    """
    start = _mark(started_at)
    setting_aside = None
    seen_result = False
    for event in events:
        if _records_a_result(event, start):
            seen_result, setting_aside = True, None
        elif seen_result and marks_not_used_yet(event):
            setting_aside = event
    return setting_aside


def not_used_reason(
    events: Iterable[dict], started_at: datetime | str | None
) -> str | None:
    """Why the last result among *events* is not used yet; None if it is not set aside."""
    event = _not_used_event(events, started_at)
    return None if event is None else _text(event.get("content"))


def _moment(value: object) -> datetime:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    raise TypeError(f"not a time: {value!r}")


def _mark(started_at: datetime | str | None) -> datetime | None:
    """The analysis mark as a time; None when there is none or it cannot be read."""
    try:
        return None if started_at is None else _moment(started_at)
    except (TypeError, ValueError):
        return None


class AnalysisStage(StrEnum):
    """Where one analysis stands (ADR-0061 6). Never stored."""

    before_run = "before_run"
    running = "running"
    awaiting_confirmation = "awaiting_confirmation"
    stopped = "stopped"
    not_used_yet = "not_used_yet"
    awaiting_reflection = "awaiting_reflection"
    finished = "finished"

    @classmethod
    def of(
        cls,
        status: DesignStatus | str,
        events: Iterable[dict],
        started_at: datetime | str | None,
    ) -> AnalysisStage:
        """The stage of a design in *status* whose journal holds *events*.

        *started_at* is the design's analysis mark (``analysis_started_at``);
        None for a record saved without one, whose events are all read. The
        first line that holds decides, in the order of ADR-0061 6. A status or
        a mark read from a file as text is read as what it says.
        """
        status = DesignStatus(status)
        events = list(events)
        if status in TERMINAL_STATUSES:
            return cls.finished
        if any(stops(e) for e in events):
            return cls.stopped
        if open_confirmations(events):
            return cls.awaiting_confirmation
        # A review of the result takes the design back from analyzing, and the
        # result stays on record (ADR-0054); one taken back without a result is
        # read before its run, to be handed over again.
        if result_on_record(status, events, started_at):
            if not_used_reason(events, started_at) is not None:
                return cls.not_used_yet
            return cls.awaiting_reflection
        if status is DesignStatus.analyzing:
            return cls.running
        return cls.before_run


def result_on_record(
    status: DesignStatus, events: list[dict], started_at: datetime | str | None
) -> bool:
    """Whether a run of a design in *status* left a result among *events*.

    A design that never entered its analysis has none, whatever reasoning its
    journal holds. The stage is not read: a result stays on record while a
    review of it holds the design (ADR-0054), and a stopped analysis may have one.
    """
    entered = (
        status is DesignStatus.analyzing
        or status in TERMINAL_STATUSES
        or started_at is not None
    )
    return entered and records_a_result(events, started_at)


# The stages a confirmation and a stop may be written from (the State Diagram
# of docs/design/epic-35-hand-over-questions.md). Only a running analysis asks:
# one before its run is read before it is handed over, and one with results has
# touched the data already (ADR-0064 1). One with results waits for its
# reflection, which ends it instead of a stop, and so does one not used yet.
ASKS_FROM = frozenset({AnalysisStage.running})
STOPS_FROM = frozenset(
    {
        AnalysisStage.before_run,
        AnalysisStage.running,
        AnalysisStage.awaiting_confirmation,
    }
)

# The stages a result is recorded from: a run writes its results while the
# analysis is under way, and a second run adds to those of the first. One that
# waits for the analyst asked before it touched the data, so it has none to
# record; a stopped or a finished one keeps the record it ended on. A design a
# review of its result holds is awaiting_reflection but not analyzing: its run
# is over, so a writer checks the status as well.
# One not used yet takes more: the analyst may look into it further (ADR-0080 4).
RECORDS_FROM = frozenset(
    {
        AnalysisStage.running,
        AnalysisStage.awaiting_reflection,
        AnalysisStage.not_used_yet,
    }
)

# The stages a result is set aside from: there is one to set aside. Marking
# again is taken, so a confirmation sent twice ends where one does; the later
# reason is the one read.
NOT_USED_FROM = frozenset(
    {AnalysisStage.awaiting_reflection, AnalysisStage.not_used_yet}
)

# The stage a delegated ending is written from, a conclusion or a "not used yet":
# a result waits for its reflection, which the dialogue agent was delegated to
# give. One not used yet has a result too, but whether to use it is the
# analyst's to decide (ADR-0089 4), so it is not in the set: a delegated reason
# laid over it would be the one read.
DELEGATED_ENDING_FROM = frozenset({AnalysisStage.awaiting_reflection})

# The stages that are over: a finished analysis has its end, and a stopped one is
# never resumed (ADR-0064). Neither holds the walk, and a node whose analyses are
# all over is analyzed unless every one of them was stopped (ADR-0061 7).
SETTLED = frozenset({AnalysisStage.finished, AnalysisStage.stopped})

# The stages the walk does not wait for (ADR-0080 5). An analysis not used yet
# is not over, so it is off the walk without being settled: the question it
# sits on is not analyzed (ADR-0080 6).
OFF_THE_WALK = SETTLED | {AnalysisStage.not_used_yet}


class Ask(NamedTuple):
    """A confirmation no answer names yet: the id an answer names, and what it asks."""

    id: str
    content: str


class NotUsed(NamedTuple):
    """Why the last result is not used yet, and who set it aside (ADR-0080).

    One value, so the judgment is never held without the reason it gave.
    """

    reason: str
    # The judgment that set the result aside when it was delegated
    # (journal.delegated_of the setting-aside event); None when the analyst did.
    delegated: str | None = None


def _text(value: object) -> str:
    # A hand-written "content: 34.6" loads as a float, not as text.
    return "" if value is None else str(value)


@dataclass(frozen=True)
class StageReading:
    """The stage of one analysis and what a reader shows beside it. Never stored.

    Read once from the design and its journal, so no reader works out again
    whether a result is on record, what is asked or why it was stopped.
    ``asks`` is empty unless the analysis waits for the analyst,
    ``stop_reason`` is None unless it was stopped, and ``not_used`` is
    None unless its result is not used yet: a finished analysis that once
    asked, stopped or was set aside carries none of them.
    """

    stage: AnalysisStage
    status: DesignStatus
    result_on_record: bool  # analysis_stage.result_on_record
    asks: tuple[Ask, ...]
    stop_reason: str | None
    not_used: NotUsed | None

    @classmethod
    def of(
        cls,
        status: DesignStatus | str,
        events: Iterable[dict],
        started_at: datetime | str | None,
    ) -> StageReading:
        """The reading of a design in *status*, as ``AnalysisStage.of`` takes it."""
        status = DesignStatus(status)
        events = list(events)
        stage = AnalysisStage.of(status, events, started_at)
        waits = stage is AnalysisStage.awaiting_confirmation
        stopped = stage is AnalysisStage.stopped
        setting_aside = (
            _not_used_event(events, started_at)
            if stage is AnalysisStage.not_used_yet
            else None
        )
        return cls(
            stage=stage,
            status=status,
            result_on_record=result_on_record(status, events, started_at),
            asks=tuple(
                Ask(str(e.get("id")), _text(e.get("content")))
                for e in open_confirmations(events)
            )
            if waits
            else (),
            stop_reason=next(
                (_text(e.get("content")) for e in events if stops(e)), None
            )
            if stopped
            else None,
            not_used=None
            if setting_aside is None
            else NotUsed(
                _text(setting_aside.get("content")), delegated_of(setting_aside)
            ),
        )

    @property
    def takes_a_result(self) -> bool:
        """Whether a run may record a result now: only while the design is analyzing."""
        return self.stage in RECORDS_FROM and self.status is DesignStatus.analyzing
