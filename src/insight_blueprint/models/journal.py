"""The parts of a journal that carry rules. A journal has no schema of its own.

Skills write the events of ``{id}_journal.yaml`` by hand. Four metadata keys
mark an event that decides the stage of an analysis, and a fifth names the
delegated judgment an event was written for (ADR-0086 5). Only the commands of
design_io write them (ADR-0064 8, ADR-0067, ADR-0080 2). They live here, in the package
the pre-write hook can import, so the hook and the stage rule read one list.
"""

from typing import cast

# A confirmation asked of the analyst, the analyst's answer to one, the reason
# an analysis was stopped, the reason its result is not used yet, and the id of
# the delegated judgment the event was written for.
JOURNAL_MARKS = ("asks_analyst", "answers", "stopped", "not_used_yet", "delegated")
# The commands of design_io that write them, in that order: every refusal of a
# hand-written mark names the same list.
MARK_COMMANDS = (
    "design_io ask-analyst, answer-analyst, stop, not-used-yet and conclude-delegated"
)


def marks_held(event: object) -> list[str]:
    """The marks of ``JOURNAL_MARKS`` in the metadata of *event*, in that order.

    Read on any type of event: a writer may not put a mark anywhere but where
    its command puts it, and the hook keeps every event that holds one. Whether
    a mark counts for the stage is read on the kind of event its command writes
    (``analysis_stage``).
    """
    if not isinstance(event, dict):
        return []
    metadata = cast(dict[str, object], event).get("metadata")
    if not isinstance(metadata, dict):
        return []
    return [mark for mark in JOURNAL_MARKS if mark in metadata]


def delegated_of(event: object) -> str | None:
    """The id of the delegated judgment *event* was written for, or None.

    Read on any type of event: the mark sits on a conclusion and on the reason
    a result is not used yet, and says who decided, not what was decided.
    """
    if "delegated" not in marks_held(event):
        return None
    judgment_id = cast(dict[str, dict[str, object]], event)["metadata"]["delegated"]
    return judgment_id if isinstance(judgment_id, str) and judgment_id else None


# The types of event a rule reads. A journal may hold other types: these are
# the ones the stage of an analysis, the open questions and the tree's checks
# tell apart, so each reader names them from here.
QUESTION = "question"
DECIDE = "decide"
CONCLUDE = "conclude"
# What /analysis-design copies in before premortem: an answer the analyst heard,
# which does not mean the analysis ran.
HEARING = "hearing"
# What a run of the notebook writes from its verdict (notebook-contract.md): a
# result review reads these, so one written after its judgment is a result the
# review never read. A reflection, a question or a guess is no result.
OBSERVE = "observe"
EVIDENCE = "evidence"
RESULT_TYPES = frozenset({OBSERVE, EVIDENCE})
