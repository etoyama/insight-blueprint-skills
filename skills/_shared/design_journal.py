"""The journal of a design and the stage read from it (Epic 39).

Owns journal I/O, ``stage_reading``, and the only writers of the journal marks
(ADR-0064 8, ADR-0067, ADR-0080, ADR-0086 5): ``ask_analyst``, ``answer_analyst``,
``stop_analysis``, ``not_used_yet`` and ``conclude_delegated``. ``design_io`` runs
its commands, so the dependency runs one way: design_io -> design_journal ->
design_files. The mark of a delegated judgment needs the delegation record of
the theme, which sits above this module: it is imported where it is used.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from insight_blueprint.models.analysis_stage import (
    ASKS_FROM,
    DELEGATED_ENDING_FROM,
    NOT_USED_FROM,
    RECORDS_FROM,
    SETTLED,
    STOPS_FROM,
    AnalysisStage,
    StageReading,
    answer,
    asks_analyst,
    conclusion,
    confirmation,
    stop,
)
from insight_blueprint.models.analysis_stage import (
    not_used_yet as not_used_yet_event,
)
from insight_blueprint.models.common import now_jst
from insight_blueprint.models.delegation import DelegatedJudgment
from insight_blueprint.models.design import DesignStatus
from insight_blueprint.models.journal import (
    MARK_COMMANDS,
    RESULT_TYPES,
    delegated_of,
    marks_held,
)
from skills._shared._atomic import atomic_write_yaml, write_lock
from skills._shared.design_files import (
    DEFAULT_BASE_DIR,
    designs_path,
    load_design,
    theme_of,
    validate_id,
    yaml_loader,
)

# ---------------------------------------------------------------------------
# Journal (skill-managed, no schema validation)
# ---------------------------------------------------------------------------


def load_journal(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict:
    """The journal of *design_id*; {} if it does not exist or is empty.

    A journal that is not a mapping raises ValueError: read as empty, its events
    would look missing instead of unreadable.
    """
    validate_id(design_id)
    return _read_journal(designs_path(base_dir) / f"{design_id}_journal.yaml")


def journal_events(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> list[dict]:
    """The events of the journal of *design_id*; [] without a journal.

    A hand-edited journal may hold anything under ``events``: only mappings are
    events, so a reader never trips over the rest.
    """
    events = load_journal(design_id, base_dir).get("events")
    return (
        [e for e in events if isinstance(e, dict)] if isinstance(events, list) else []
    )


def write_journal(
    design_id: str, data: dict, base_dir: Path = DEFAULT_BASE_DIR
) -> None:
    with write_lock(base_dir):
        validate_id(design_id)
        atomic_write_yaml(designs_path(base_dir) / f"{design_id}_journal.yaml", data)


def append_journal_event(
    design_id: str, event_fields: dict, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Append an event to the journal of *design_id* and return it as written.

    The id is one past the highest ``{design_id}-E{nn}`` and ``created_at`` is
    set here. A journal that does not exist yet gets the header
    ``/analysis-journal`` writes. A journal that is not a mapping with a list of
    events is refused and left untouched: reading it as empty would overwrite it.
    The marks of a confirmation, an answer, a stop, a result not used yet and a
    delegated judgment are refused here, so a writer through this module goes
    through ``ask_analyst``, ``answer_analyst``, ``stop_analysis``,
    ``not_used_yet`` or ``conclude_delegated``. A journal written by hand is held
    to the same rule by the skills' own text (analysis-journal, ADR-0064 8).
    """
    _refuse_marks(event_fields)
    return _append_event(design_id, event_fields, base_dir)


def _refuse_marks(event_fields: dict) -> None:
    if marked := marks_held(event_fields):
        raise ValueError(f"metadata.{marked[0]} is written only by {MARK_COMMANDS}")


def append_journal_events(
    design_id: str, events: list[dict], base_dir: Path = DEFAULT_BASE_DIR
) -> list[dict]:
    """Append *events* to the journal of *design_id*, in order, and return them as written.

    The way an execution agent records its results: the read and the write sit
    in one lock, so a stop the dialogue agent writes meanwhile is not lost, and
    neither are these (ADR-0062 2). All of them are written or none. Each event
    holds a ``type`` and a ``content``; a mark is refused as in
    ``append_journal_event``. Only an analysis under way takes a result
    (``RECORDS_FROM``): the agent of a stopped one learns here that it was
    stopped (ADR-0064 7).
    """
    if not isinstance(events, list) or not events:
        raise ValueError("events is empty: give a list of events to append")
    for event in events:
        if not isinstance(event, dict):
            raise ValueError(f"an event is a mapping, not {event!r}")
        _required_text(event.get("type"), "the type of an event")
        _required_text(event.get("content"), "the content of an event")
        _refuse_marks(event)
    with write_lock(base_dir):
        reading = stage_reading(design_id, base_dir)
        if not reading.takes_a_result:
            # A design a review of its result holds is past its run: say its status.
            held = (
                reading.stage if reading.stage not in RECORDS_FROM else reading.status
            )
            raise ValueError(
                f"{design_id} is {held.value}: it takes no new result. "
                "Record nothing more and return"
            )
        return _append_events(design_id, events, base_dir)


def _append_event(design_id: str, event_fields: dict, base_dir: Path) -> dict:
    return _append_events(design_id, [event_fields], base_dir)[0]


def _append_events(
    design_id: str, events_fields: list[dict], base_dir: Path
) -> list[dict]:
    """Append the events in one read and one write, so all of them land or none."""
    with write_lock(base_dir):
        validate_id(design_id)
        path = designs_path(base_dir) / f"{design_id}_journal.yaml"
        now = now_jst().isoformat()
        journal = _read_journal(path)
        if not journal:
            journal = {
                "metadata": {"design_id": design_id, "created_at": now},
                "events": [],
            }
        events = journal.get("events") or []
        if not isinstance(events, list):
            raise ValueError(f"'events' in {path.name} is not a list")
        taken = [
            int(m[1])
            for e in events
            if isinstance(e, dict)
            and (m := re.fullmatch(rf"{re.escape(design_id)}-E(\d+)", str(e.get("id"))))
        ]
        first = max(taken, default=0) + 1
        added = [
            # The id and the time are given here, whatever the caller passed:
            # a second event with an id in use would make an answer ambiguous.
            {
                "id": f"{design_id}-E{number:02d}",
                **{k: v for k, v in fields.items() if k not in ("id", "created_at")},
                "created_at": now,
            }
            for number, fields in enumerate(events_fields, start=first)
        ]
        journal["events"] = [*events, *added]
        metadata = journal.get("metadata")
        if not isinstance(metadata, dict):
            metadata = journal["metadata"] = {}
        metadata["updated_at"] = now
        write_journal(design_id, journal, base_dir)
        return added


def _read_journal(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = yaml_loader().load(f)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name} is not a mapping")
    return data


# ---------------------------------------------------------------------------
# Confirmations, answers and stops (ADR-0064 8): the only writers of the marks
# ---------------------------------------------------------------------------


def _required_text(text: str | None, what: str) -> str:
    """*text* itself; ValueError if it is missing or blank (a payload may omit it)."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"{what} is empty")
    return text


def stage_reading(
    design_id: str, base_dir: Path = DEFAULT_BASE_DIR, design: dict | None = None
) -> StageReading:
    """The stage of *design_id* and what goes with it, read from its design and journal.

    *design* is the file of the design when the caller already read it.
    Raises ValueError if the design does not exist or has no valid status.
    """
    if design is None:
        design = load_design(design_id, base_dir)
        if not design:
            raise ValueError(f"Design '{design_id}' not found")
    try:
        status = DesignStatus(design.get("status"))
    except ValueError:
        raise ValueError(
            f"Design '{design_id}' on disk has no valid status: repair it first"
        ) from None
    events = journal_events(design_id, base_dir)
    return StageReading.of(status, events, design.get("analysis_started_at"))


def stage_report(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict:
    """The reading of *design_id* as ``design_io stage`` prints it.

    What a skill reads instead of working these out from the status and the
    journal. ``asks`` lists the confirmations no answer names yet, each with
    the id an answer names; ``stop_reason`` is the reason of a stop, and
    ``not_used_reason`` the reason a result is not used yet.
    """
    reading = stage_reading(design_id, base_dir)
    return {
        "design_id": design_id,
        "stage": reading.stage.value,
        "result_on_record": reading.result_on_record,
        "asks": [ask._asdict() for ask in reading.asks],
        "stop_reason": reading.stop_reason,
        "not_used_reason": reading.not_used_reason,
    }


def _check_stage(
    design_id: str, allowed: frozenset[AnalysisStage], refusal: str, base_dir: Path
) -> None:
    """ValueError saying *refusal* unless the stage of *design_id* is in *allowed*."""
    stage = stage_reading(design_id, base_dir).stage
    if stage not in allowed:
        raise ValueError(f"{design_id} is {stage.value}: {refusal}")


def ask_analyst(
    design_id: str, content: str | None, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Record that a running analysis waits for the analyst, and what it asks.

    *content* says what the analysis cannot go on without changing (ADR-0064 1).
    """
    content = _required_text(content, "the confirmation")
    with write_lock(base_dir):
        _check_stage(
            design_id, ASKS_FROM, "only a running analysis asks the analyst", base_dir
        )
        return _append_event(design_id, confirmation(content), base_dir)


def answer_analyst(
    design_id: str,
    question_id: str | None,
    content: str | None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Record the analyst's answer to the confirmation *question_id*."""
    content = _required_text(content, "the answer")
    with write_lock(base_dir):
        reading = stage_reading(design_id, base_dir)
        # A stopped or finished analysis asks nothing, so it is named here
        # instead of saying its confirmation was answered.
        if reading.stage in SETTLED:
            raise ValueError(
                f"{design_id} is {reading.stage.value}: it takes no answer"
            )
        if not any(ask.id == question_id for ask in reading.asks):
            events = journal_events(design_id, base_dir)
            if not any(e.get("id") == question_id and asks_analyst(e) for e in events):
                raise ValueError(
                    f"{question_id} is not a confirmation in the journal of {design_id}"
                )
            raise ValueError(f"{question_id} is already answered")
        return _append_event(design_id, answer(str(question_id), content), base_dir)


def stop_analysis(
    design_id: str, reason: str | None, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Record why the analysis of *design_id* stops. Its status does not change.

    A stopped analysis is not resumed: to try again, derive another design
    (ADR-0064 7).
    """
    reason = _required_text(reason, "the reason")
    with write_lock(base_dir):
        _check_stage(design_id, STOPS_FROM, "it cannot be stopped", base_dir)
        return _append_event(design_id, stop(reason), base_dir)


def not_used_yet(
    design_id: str,
    reason: str | None,
    base_dir: Path = DEFAULT_BASE_DIR,
    *,
    delegated: str | None = None,
) -> dict:
    """Record why the result of *design_id* is not used yet. Its status does not change.

    The analysis is not over: it takes more results, and a result written
    after this one waits for its reflection again (ADR-0080 3, 4).

    *delegated* is the id of the judgment of the gate ``endings`` that set the
    result aside for the analyst (ADR-0089 2, 3): the event then holds that
    mark too, and is written only if ``tree_io judge`` wrote the judgment, over
    a result that waits for its reflection (ADR-0089 4).
    """
    reason = _required_text(reason, "the reason")
    with write_lock(base_dir):
        if delegated is None:
            _check_stage(
                design_id,
                NOT_USED_FROM,
                "only a result on record is set aside as not used yet",
                base_dir,
            )
        else:
            _check_stage(
                design_id,
                DELEGATED_ENDING_FROM,
                "a delegated not used yet is written only for a result that "
                "waits for its reflection; the analyst decides any other",
                base_dir,
            )
            _require_endings_judgment(design_id, delegated, base_dir)
        return _append_event(design_id, not_used_yet_event(reason, delegated), base_dir)


def conclude_delegated(
    design_id: str,
    content: str | None,
    *,
    delegated: str | None,
    resolves: Sequence[str] = (),
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Record the conclusion the delegated judgment *delegated* came to. The status does not change.

    The only writer of a conclusion that holds the mark (ADR-0086 5):
    ``design_io transition`` then moves the design, as after any reflection.
    *resolves* names the questions of the journal the conclusion settles.
    """
    content = _required_text(content, "the conclusion")
    delegated = _required_text(delegated, "delegated (the id of the judgment)")
    if isinstance(resolves, str) or not all(isinstance(r, str) for r in resolves):
        raise ValueError("resolves: a list of the ids of the events it resolves")
    with write_lock(base_dir):
        _check_stage(
            design_id,
            DELEGATED_ENDING_FROM,
            "a delegated conclusion is written only for a result that waits "
            "for its reflection; the analyst decides any other",
            base_dir,
        )
        # A result a review holds is awaiting_reflection too, and the review the
        # analyst asked for has not passed: it is set aside, never concluded.
        if load_design(design_id, base_dir).get("status") in _HELD_BY_REVIEW:
            raise ValueError(
                f"{design_id}: a review of its result holds it, so a delegated "
                "conclusion waits for the review; set it aside with design_io "
                "not-used-yet under a judgment of its own, or ask the analyst"
            )
        judgment = _require_endings_judgment(design_id, delegated, base_dir)
        _require_a_review_that_passed(judgment, design_id)
        # The review read the result there was when the judgment was written;
        # a result computed again since is one no agent reviewed.
        if _a_result_after(journal_events(design_id, base_dir), judgment.created_at):
            raise ValueError(
                f"delegated: {design_id} holds a result newer than {judgment.id}, "
                "which its result_review never read: have it reviewed and write "
                "a new judgment"
            )
        return _append_event(
            design_id, conclusion(content, list(resolves), delegated), base_dir
        )


_HELD_BY_REVIEW = frozenset({"in_review", "revision_requested"})


def _a_result_after(events: list[dict], moment: datetime) -> bool:
    """Whether *events* hold a result written after *moment*.

    Only what a run writes from its verdict is a result (``RESULT_TYPES``):
    the answers of Step 3 come after the judgment by design. A result whose
    time does not compare with *moment* (none, unreadable, or without a zone,
    as a hand-written one may be) counts as newer, the side that asks for a
    new review, as ``models/delegation.py::_since`` does.
    """
    return any(
        event.get("type") in RESULT_TYPES and _written_after(event, moment)
        for event in events
    )


def _written_after(event: dict, moment: datetime) -> bool:
    try:
        written = datetime.fromisoformat(str(event.get("created_at")))
    except ValueError:
        return True
    return written.tzinfo is None or written > moment


def _require_a_review_that_passed(judgment: DelegatedJudgment, design_id: str) -> None:
    """Raise unless an agent that did not write the result reviewed it and nothing held it (ADR-0089)."""
    check = judgment.check_of(design_id)
    if check is None:
        raise ValueError(
            f"delegated: {judgment.id} holds no result_review of {design_id}: a "
            "delegated conclusion is written only after an agent that did not "
            "write the result reviewed it; write the judgment again with its check"
        )
    if not check.passed:
        raise ValueError(
            f"delegated: the result_review of {design_id} in {judgment.id} has a "
            "point on the denominator, the grain or the primary metric, so it is "
            "not concluded: set it aside with design_io not-used-yet, with the "
            "points as the reason"
        )


def _require_endings_judgment(
    design_id: str, judgment_id: str, base_dir: Path
) -> DelegatedJudgment:
    """The judgment of ``endings`` *judgment_id* on *design_id*, in force and not yet used; raise otherwise."""
    # Imported here: both sit above this module (they read designs through design_io).
    from insight_blueprint.models.delegation import DelegatedGate
    from skills._shared.tree_delegation import load_delegation, require_judgment
    from skills._shared.tree_read import load_tree_model

    theme_id = theme_of(design_id)
    if theme_id is None:
        raise ValueError(
            f"delegated: {design_id} names no theme, so no judgment was "
            "delegated for it"
        )
    tree = load_tree_model(theme_id, base_dir)
    require_judgment(tree, judgment_id, DelegatedGate.endings, design_id, base_dir)
    if any(
        delegated_of(event) == judgment_id
        for event in journal_events(design_id, base_dir)
    ):
        # One judgment ends a design once: a second ending would rest on a
        # reason written for the first.
        raise ValueError(
            f"delegated: an ending of {design_id} already names {judgment_id}: "
            "write the next judgment with tree_io judge first"
        )
    record = load_delegation(theme_id, base_dir)
    assert record is not None  # require_judgment found the judgment in it
    judgment = record.judgment(judgment_id)
    assert judgment is not None
    return judgment
