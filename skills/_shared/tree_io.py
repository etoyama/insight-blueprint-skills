"""YAML I/O for the question tree of a theme (Epic 18, ADR-0024).

The canonical file is ``.insight/themes/{theme_id}_tree.yaml``. Skills call this
instead of writing the file themselves. Every write is checked against the
``QuestionTree`` schema first (``insight_blueprint.validate.validate_tree_schema``):
the pre-write hook only guards the Write/Edit tool path, not direct python writes.
Each writer holds ``write_lock`` from reading the tree to writing it back
(ADR-0062), so two writers at once never lose each other's change.

Progress is never written. What is derived from the tree (``progress``,
``position``, ``changes``, ``handover``, the generated view ``render`` writes) lives in
``tree_read``; the CLI here runs those commands too.

Usage from a skill (CLI):
    echo '<json>' | python -m skills._shared.tree_io create --base-dir .insight
    echo '{"answers": [...]}' | python -m skills._shared.tree_io answer --theme LIB
    echo '{"answers": [...]}' | python -m skills._shared.tree_io answer --theme LIB \\
        --dry-run   # the same check, and nothing is written
    echo '{"round": 2, "choices": {"1": "stated"}}' | python -m skills._shared.tree_io \\
        confirm --theme LIB   # the answers chosen on the screen; --dry-run writes nothing
    python -m skills._shared.tree_io render --design LIB-H01   # the analysis note
    python -m skills._shared.tree_io render --theme LIB --upload   # the page to upload
    python -m skills._shared.tree_io chat --theme LIB   # the strength screen as chat text
    echo '{"round": 2, "choices": {"1": "stated"}}' | python -m skills._shared.tree_io \\
        chat --theme LIB --with-reply   # the proposal, once the analyst has chosen
    python -m skills._shared.tree_io changes --theme LIB   # what each answer changed
    echo '{"answers": [...]}' | python -m skills._shared.tree_io changes --theme LIB \\
        --with-answers   # the same, as if those answers were written
    echo '{"text": "..."}' | python -m skills._shared.tree_io join --theme LIB \\
        # the answer to the subject said in one go, once the round is confirmed
    python -m skills._shared.tree_io report --theme LIB   # .insight/reports/LIB.md

Exit 0: done. Exit 1: error (message on stderr). Exit 3 (answer, propose, confirm,
join, decide and report only): nothing was written, and why is in the JSON on stdout: the
check found violations (answer, propose, confirm, join, decide), or no report can be
trusted (report, its ``reasons``).
``answer --dry-run`` never writes: it exits 3 when the check found violations and
0 when it found none.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NamedTuple, TypedDict

from pydantic import BaseModel, TypeAdapter
from ruamel.yaml import YAMLError

from insight_blueprint.models.analysis_stage import SETTLED, AnalysisStage
from insight_blueprint.models.common import now_jst
from insight_blueprint.models.journal import HEARING, QUESTION
from insight_blueprint.models.proposal import (
    ProposedSentence,
    RaisedKind,
    RoundProposal,
    StrengthChoice,
)
from insight_blueprint.models.tree import (
    Answer,
    AnswerDraft,
    AnswerStatement,
    NextCandidate,
    QuestionNode,
    QuestionTree,
    RootRevision,
    StatementKind,
    TreeDecision,
    TreeDecisionKind,
    design_id_of,
)
from insight_blueprint.validate import validate_tree_schema
from skills._shared._atomic import atomic_write_yaml, write_lock
from skills._shared._stdin import read_payload
from skills._shared.design_io import (
    DEFAULT_BASE_DIR,
    append_journal_event,
    journal_events,
    resolve_base_dir,
    stage_reading,
)
from skills._shared.tree_check import (
    check_last_decision,
    check_tree,
    designs_without_verdict,
    reported,
)
from skills._shared.tree_proposal import (
    chosen_of,
    confirmed_answers,
    left_out_below,
    load_proposal,
    proposal_path,
    require_no_review,
    require_set_aside,
    reworded_kept,
    set_aside_offered,
    spoken_lines,
    subject_draft,
)
from skills._shared.tree_read import (
    ReportStop,
    WalkState,
    analysed_since_as_json,
    analysed_since_of,
    changes_of,
    chat,
    handover,
    load_tree,
    load_tree_model,
    named_like_its_file,
    position,
    progress,
    render,
    render_design,
    report,
    require_design,
    statement_changes_of,
    tree_path,
)


def _dump(model: BaseModel) -> dict:
    """*model* as it is written to the file and returned to a caller."""
    return model.model_dump(mode="json", exclude_none=True, exclude_defaults=True)


def _checked(tree: QuestionTree, theme_id: str) -> QuestionTree:
    """*tree* after every check of the schema has run again.

    Commands change a loaded tree in place, which pydantic does not check, so
    the invariants that span nodes are checked here. Raises pydantic
    ``ValidationError`` (a ValueError).
    """
    return named_like_its_file(validate_tree_schema(_dump(tree)), theme_id)


def _save(checked: QuestionTree, theme_id: str, base_dir: Path) -> QuestionTree:
    """Write a tree that ``_checked`` returned to the file of *theme_id*.

    The path comes from the caller's theme, never from the content, so a tree
    that names another theme cannot redirect the write.
    """
    atomic_write_yaml(tree_path(theme_id, base_dir), _dump(checked))
    return checked


def _write_tree(tree: QuestionTree, theme_id: str, base_dir: Path) -> QuestionTree:
    """Check *tree* and write it; an invalid tree raises and nothing is written."""
    return _save(_checked(tree, theme_id), theme_id, base_dir)


def create_tree(
    *, theme_id: str, question: str, aim: dict, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Create the tree of a theme with its root question and first root revision."""
    with write_lock(base_dir):
        if tree_path(theme_id, base_dir).exists():
            raise ValueError(f"The question tree of theme '{theme_id}' already exists")
        revision = {
            "revision": 1,
            "question": question,
            "aim": aim,
            "created_at": now_jst(),
        }
        tree = {
            "theme_id": theme_id,
            "root_revisions": [revision],
            "nodes": [{"id": f"{theme_id}-Q01", "question": question}],
        }
        checked = named_like_its_file(validate_tree_schema(tree), theme_id)
        return _dump(_save(checked, theme_id, base_dir))


def _next_node_id(tree: QuestionTree) -> str:
    prefix = f"{tree.theme_id}-Q"
    max_n = max(int(n.id[len(prefix) :]) for n in tree.nodes)
    return f"{prefix}{max_n + 1:02d}"


def _require_question_event(event_id: str, base_dir: Path) -> None:
    events = journal_events(design_id_of(event_id), base_dir)
    event = next((e for e in events if e.get("id") == event_id), None)
    if event is None:
        raise ValueError(f"journal event '{event_id}' not found")
    if event.get("type") != QUESTION:
        raise ValueError(
            f"journal event '{event_id}' is not a question (type: {event.get('type')})"
        )


def add_node(
    theme_id: str,
    *,
    question: str,
    parent_question_id: str | None,
    contribution: str = "",
    origin_event_id: str | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Add a node under *parent_question_id* and return it.

    With *origin_event_id* this promotes a journal ``question``: the event must
    exist and be a question.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        node_id = _next_node_id(tree)
        tree.nodes.append(
            QuestionNode.model_validate(
                {
                    "id": node_id,
                    "question": question,
                    "parent_question_id": parent_question_id,
                    "contribution": contribution,
                    "origin_event_id": origin_event_id,
                }
            )
        )
        # The shape is checked before the journal is read, so a malformed event id
        # never reaches a path.
        checked = _checked(tree, theme_id)
        if origin_event_id is not None:
            _require_question_event(origin_event_id, base_dir)
        return _dump(_save(checked, theme_id, base_dir).node(node_id))


def link_design(
    theme_id: str, node_id: str, design_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Link a design of the same theme to a node and return the node. Idempotent."""
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        node = tree.node(node_id)
        design_theme = require_design(design_id, base_dir).get("theme_id")
        if design_theme != theme_id:
            raise ValueError(
                f"design '{design_id}' belongs to theme '{design_theme}', not '{theme_id}'"
            )
        if design_id not in node.design_ids:
            node.design_ids.append(design_id)
        return _dump(_write_tree(tree, theme_id, base_dir).node(node_id))


def link_derived_design(
    theme_id: str, design_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Link a derived design to every node its parent is linked to. Idempotent.

    A derived design is another hypothesis for the question its parent answers,
    so nobody is asked for the node. ``node_ids`` is empty when the parent is
    on no node or the theme has no tree: nothing is written then.
    """
    with write_lock(base_dir):
        design = require_design(design_id, base_dir)
        parent_id = design.get("parent_id")
        if not parent_id:
            raise ValueError(f"design '{design_id}' has no parent_id")
        design_theme = design.get("theme_id")
        if design_theme != theme_id:
            raise ValueError(
                f"design '{design_id}' belongs to theme '{design_theme}', not '{theme_id}'"
            )
        result = {"design_id": design_id, "parent_id": parent_id, "node_ids": []}
        if not load_tree(theme_id, base_dir):
            return result
        tree = load_tree_model(theme_id, base_dir)
        shared = [n for n in tree.nodes if parent_id in n.design_ids]
        missing = [node for node in shared if design_id not in node.design_ids]
        for node in missing:
            node.design_ids.append(design_id)
        if missing:
            _write_tree(tree, theme_id, base_dir)
        return {**result, "node_ids": [node.id for node in shared]}


def revise_root(
    theme_id: str,
    *,
    question: str | None = None,
    aim: dict | None = None,
    bump: bool,
    reason: str = "",
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Change the root question or the aim, and return the tree.

    *bump* appends a new root revision, which needs *reason*. Without it the
    current revision is reworded in place and answers keep their revision.
    """
    with write_lock(base_dir):
        # The payload is JSON a model wrote; "false" as a string would bump.
        if not isinstance(bump, bool):
            raise ValueError("bump must be true or false")
        if question is None and aim is None:
            raise ValueError("revise-root needs a new question or aim")
        if reason and not bump:
            raise ValueError(
                "a reason is kept only with a bump; without one it is lost"
            )
        tree = load_tree_model(theme_id, base_dir)
        current = tree.current_revision()
        revised = current.model_dump()
        if question is not None:
            revised["question"] = question
        if aim is not None:
            revised["aim"] = aim
        if bump:
            revised |= {
                "revision": current.revision + 1,
                "reason": reason,
                "created_at": now_jst(),
            }
            tree.root_revisions.append(RootRevision.model_validate(revised))
        else:
            tree.root_revisions[-1] = RootRevision.model_validate(revised)
        tree.root().question = tree.current_revision().question
        return _dump(_write_tree(tree, theme_id, base_dir))


def decide(
    theme_id: str,
    *,
    kind: str,
    node_id: str,
    reason: str,
    cites: Sequence[str] = (),
    with_node_ids: Sequence[str] = (),
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Append a decision to the tree and return it, if its cites pass the check.

    *with_node_ids* names the questions handed over together with *node_id*
    (ADR-0061 1). They take no kind: the kind says how *node_id* stands to the
    questions the decision before named.

    The round is never passed: a ``start`` is taken at round 0, any other kind
    at the last reflection round, which is the one whose answers it was made on.

    *cites* names the journal events the reason rests on (ADR-0058). A decision
    that cites is checked before it is saved, and with any violation nothing is
    saved: the result is then ``{"violations": [...]}`` instead of the decision.
    A reason without cites is not checked.
    """
    with write_lock(base_dir):
        is_start = TreeDecisionKind(kind) is TreeDecisionKind.start
        tree = load_tree_model(theme_id, base_dir)
        tree.decisions.append(
            TreeDecision.model_validate(
                {
                    "round": 0 if is_start else tree.current_round(),
                    "kind": kind,
                    "node_id": node_id,
                    "with_node_ids": with_node_ids,
                    "reason": reason,
                    "cites": cites,
                    "created_at": now_jst(),
                }
            )
        )
        # Checked before the journals are read, so a malformed cite never reaches a path.
        candidate_tree = _checked(tree, theme_id)
        violations = [
            reported(v) for v in check_last_decision(candidate_tree, base_dir)
        ]
        if violations:
            return {"violations": violations}
        return _dump(_save(candidate_tree, theme_id, base_dir).decisions[-1])


def candidates(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> list[dict]:
    """The next candidates: untouched nodes, each with its notes when it has any."""
    return [
        {
            "id": node.id,
            "question": node.question,
            "parent_question_id": node.parent_question_id,
            "contribution": node.contribution,
            **(
                {"next_candidate": _dump(node.next_candidate)}
                if node.next_candidate is not None
                else {}
            ),
        }
        for node in load_tree_model(theme_id, base_dir).untouched_nodes()
    ]


def candidate(
    theme_id: str,
    node_id: str,
    *,
    ask: str = "",
    changes_if: str = "",
    known: str = "",
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Replace the notes of a node and return it; a recorded answer is kept.

    The answer answers the old question, so *ask* cannot change while one is
    recorded.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        node = tree.node(node_id)
        note = node.next_candidate
        recorded = note if note is not None and note.answer else None
        if recorded is not None and ask != recorded.ask:
            raise ValueError(
                f"{node_id} already has an answer to its ask; the ask cannot change"
            )
        node.next_candidate = NextCandidate.model_validate(
            (recorded.model_dump() if recorded is not None else {})
            | {"ask": ask, "changes_if": changes_if, "known": known}
        )
        return _dump(_write_tree(tree, theme_id, base_dir).node(node_id))


def hear(
    theme_id: str,
    node_id: str,
    *,
    answer: str,
    answered_by: str,
    answered_at: str,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Record the answer a person gave to the ask of a node and return the node.

    Recording again replaces the answer.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        node = tree.node(node_id)
        note = node.next_candidate
        if note is None or not note.ask:
            raise ValueError(f"{node_id} has no ask to answer")
        node.next_candidate = NextCandidate.model_validate(
            note.model_dump()
            | {"answer": answer, "answered_by": answered_by, "answered_at": answered_at}
        )
        return _dump(_write_tree(tree, theme_id, base_dir).node(node_id))


def copy_hearing(
    theme_id: str,
    node_id: str,
    design_id: str,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Copy the recorded answer of a node into the journal of *design_id*.

    The text goes in verbatim, by code, so a model never retypes it. It is
    written once: the same answer already in the journal is not written again.
    A design in a terminal status is refused: nothing is added to its journal.
    """
    with write_lock(base_dir):
        node = load_tree_model(theme_id, base_dir).node(node_id)
        if design_id not in node.design_ids:
            raise ValueError(f"design '{design_id}' is not linked to {node_id}")
        note = node.next_candidate
        if note is None or not note.answer:
            return {"copied": False, "reason": f"{node_id} has no answer to copy"}

        assert note.answered_at is not None  # the model requires it with an answer
        metadata = {
            "node_id": node_id,
            "ask": note.ask,
            "answered_by": note.answered_by,
            "answered_at": note.answered_at.isoformat(),
        }
        same = {k: metadata[k] for k in ("node_id", "answered_by", "answered_at")}
        for existing in journal_events(design_id, base_dir):
            old = existing.get("metadata")
            old = old if isinstance(old, dict) else {}
            # YAML reads an unquoted date back as a date, not the string we wrote.
            if (
                existing.get("type") == HEARING
                and existing.get("content") == note.answer
                and {k: str(old.get(k)) for k in same} == same
            ):
                return {
                    "copied": False,
                    "reason": "the answer is already in the journal",
                }

        design = require_design(design_id, base_dir)
        # A finished analysis keeps the record it ended on, and a stopped one
        # is not resumed (ADR-0064 7).
        reading = stage_reading(design_id, base_dir, design)
        if reading.stage in SETTLED:
            # A finished design is named by its status, as the analyst knows it.
            ended = reading.stage is AnalysisStage.finished
            said = reading.status if ended else reading.stage
            raise ValueError(
                f"{design_id} is {said.value}: it takes no new hearing. "
                f"The answer stays on {node_id}; copy it into the next design linked there"
            )

        event = append_journal_event(
            design_id,
            {"type": HEARING, "content": note.answer, "metadata": metadata},
            base_dir,
        )
        return {"copied": True, "event": event}


class RoundCheck(TypedDict):
    """What ``answer`` gives back: the round, and what was written, unchanged or refused."""

    round: int
    root_revision: int
    written: list[dict]
    unchanged: list[str]
    violations: list[dict]


def answer(
    theme_id: str, *, answers: list[dict], base_dir: Path = DEFAULT_BASE_DIR
) -> RoundCheck:
    """Append one reflection round of answers, if the cited-answer check passes.

    *answers* holds ``{"node_id", "statements"}`` entries. The round and the root
    revision are never passed: the round is one past the highest in the tree, and
    the root revision is the current one. An entry whose statements equal the
    node's current answer, given under the current root revision, is unchanged
    and not written. The candidate tree is checked before it is saved, and with
    any violation in a node being written nothing is saved: the result then has
    those ``violations`` and an empty ``written``.

    ``round`` in the result is the last round the tree holds after the call: the
    new round when answers were written, the earlier one when none were. A
    violation carries the round its answer would have had.
    """
    with write_lock(base_dir):
        check, tree = _checked_round(theme_id, answers, base_dir)
        if tree is not None and check["written"]:
            _save(tree, theme_id, base_dir)
            check["round"] += 1
        return check


class DraftCheck(RoundCheck):
    """What ``check_draft`` gives back: the result of ``answer``, and what may be shown."""

    statement_changes: list[dict[str, Any]] | None


class ConfirmCheck(RoundCheck):
    """What ``confirm`` gives back: the result of ``answer``, and whether the decision is written."""

    decided: bool


def check_draft(
    theme_id: str, *, answers: list[dict], base_dir: Path = DEFAULT_BASE_DIR
) -> DraftCheck:
    """Check the answers ``answer`` takes as it would, and write nothing (ADR-0075).

    The result is the one ``answer`` would give, with two differences. ``round``
    stays the last round the tree holds, and ``written`` names the nodes a write
    would write. ``statement_changes`` holds, for each of those nodes whose
    statements change, what its draft changes in its current answer, statement by
    statement. A node written with the same statements, in another order or for a
    newer root revision, has no entry. It is ``None`` with any violation, so a
    statement that did not pass is never in the result: a skill shows the analyst
    a draft only from here, and shows one when the list is not empty.
    """
    # No write lock: nothing is written, and each file is replaced whole when it is.
    check, tree = _checked_round(theme_id, answers, base_dir)
    written = [w["node_id"] for w in check["written"]]
    return DraftCheck(
        **check,
        statement_changes=None if tree is None else _changed(tree, written),
    )


def _changed(tree: QuestionTree, written: list[str]) -> list[dict[str, Any]]:
    """The statement changes of the written nodes that add, remove or reword one."""
    return [
        change
        for change in statement_changes_of(tree, written)
        if change["added"] or change["removed"] or change["reworded"]
    ]


class _Candidate(NamedTuple):
    """The tree with one more round appended, and what the round holds."""

    tree: QuestionTree
    round: int
    root_revision: int
    written: list[dict]
    unchanged: list[str]


def _candidate(theme_id: str, answers: list[dict], base_dir: Path) -> _Candidate:
    """The tree as ``answer`` would leave it, not yet checked against the journals."""
    # The payload is JSON a model wrote, so it is parsed before anything reads it.
    entries = TypeAdapter(list[AnswerDraft]).validate_python(answers)
    tree = load_tree_model(theme_id, base_dir)
    last_round = tree.current_round()
    revision = tree.current_revision().revision
    written, unchanged = _append_round(tree, entries)
    # Checked before the journals are read, so a malformed cite never reaches a path.
    return _Candidate(
        _checked(tree, theme_id), last_round, revision, written, unchanged
    )


def _checked_round(
    theme_id: str, answers: list[dict], base_dir: Path
) -> tuple[RoundCheck, QuestionTree | None]:
    """What ``answer`` gives back before it saves, and the tree it would save.

    The tree is ``None`` when a violation refuses the round, and ``written`` is
    then empty. The one path to the violations of an answer, written or not, so
    ``check_draft`` reports what a write would.
    """
    candidate = _candidate(theme_id, answers, base_dir)
    being_written = {w["node_id"] for w in candidate.written}
    violations = [
        reported(v)
        for v in (check_tree(candidate.tree, base_dir) if being_written else [])
        if v.node_id in being_written
    ]
    check = RoundCheck(
        round=candidate.round,
        root_revision=candidate.root_revision,
        written=[] if violations else candidate.written,
        unchanged=candidate.unchanged,
        violations=violations,
    )
    return check, None if violations else candidate.tree


def _append_round(
    tree: QuestionTree, entries: list[AnswerDraft]
) -> tuple[list[dict], list[str]]:
    """Append the next round to *tree* in place; return what was written and what was not."""
    names = [entry.node_id for entry in entries]
    if len(set(names)) != len(names):
        raise ValueError("a node can be answered only once in one round")
    next_round = tree.current_round() + 1
    revision = tree.current_revision().revision
    written: list[dict] = []
    unchanged: list[str] = []
    for entry in entries:
        node = tree.node(entry.node_id)
        last = node.current_answer()
        same = last is not None and last.statements == entry.statements
        if last is not None and same and last.root_revision == revision:
            unchanged.append(entry.node_id)
            continue
        written.append(
            {
                "node_id": entry.node_id,
                "previous_round": last.round if last else None,
                # The same statements, written again for a newer root revision.
                "restated": same,
            }
        )
        node.answers.append(
            Answer(
                round=next_round,
                root_revision=revision,
                statements=entry.statements,
                created_at=now_jst(),
            )
        )
    return written, unchanged


def propose(
    theme_id: str,
    *,
    sentences: list[dict],
    answers: list[dict] | None = None,
    left_out: dict[str, str] | None = None,
    review_advised: list[str] | None = None,
    spoken_kept: dict[str, str] | None = None,
    expected_questions: list[dict] | None = None,
    not_yet: list[dict] | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Write the proposal of the round, if every statement in it passes the check.

    *sentences* are the sentences of the subject that change, each with the
    statements every choice of strength would write, and none when only answers
    below change; *answers* are the answers
    to the questions below, as ``answer`` takes them. The subject is checked as
    a draft once per choice (all stated, all suggested, all undetermined), each
    time with *answers*, on the path ``answer --dry-run`` takes: a statement is
    checked on its own, so the three drafts cover every variant. With any
    violation nothing is written and the result holds the ``violations``. The
    tree, the designs and the journals are never written (ADR-0081 1).

    *left_out* gives, by event id, why each result new to the list below the
    subject is cited by no sentence; *review_advised* names the designs whose
    result is better reviewed first. A proposal that does not fit the tree
    raises ``ValueError``.

    What is only said goes through the same check, as a statement that cites
    what the statements beside it cite (ADR-0081 2): the ``spoken`` of each
    variant, *spoken_kept* (how each statement no sentence rewrites is said, by
    its text), the answers of *expected_questions* and the text of *not_yet*.
    A violation of one names it in ``where``.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        proposal = RoundProposal.model_validate(
            {
                "theme_id": theme_id,
                "round": tree.current_round(),
                "decisions": len(tree.decisions),
                "sentences": sentences,
                "answers": answers or [],
                "left_out": left_out or {},
                "review_advised": review_advised or [],
                "spoken_kept": spoken_kept or {},
                "expected_questions": expected_questions or [],
                "not_yet": not_yet or [],
            }
        )
        _require_it_fits(tree, proposal, base_dir)
        violations = _proposal_violations(tree, proposal, base_dir)
        if violations:
            return {"written": False, "violations": violations}
        path = proposal_path(theme_id, base_dir)
        atomic_write_yaml(path, _dump(proposal))
        return {
            "written": True,
            "path": str(path),
            "round": proposal.round,
            "violations": [],
        }


def confirm(
    theme_id: str,
    *,
    round: int,  # noqa: A002 - the word of the reply's first line
    choices: dict[str, str],
    set_aside: list[str] | None = None,
    removed: list[str] | None = None,
    view: dict | None = None,
    dry_run: bool = False,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> ConfirmCheck | DraftCheck:
    """Write the answers the analyst chose on the strength screen (ADR-0078, US-4).

    *round* is the round the reply names, the one the proposal would write;
    *choices* gives the choice of each sentence by its number from 1;
    *set_aside* names the analyses whose result is not used yet, each marked
    with ``design_io not-used-yet`` before the write; *removed* names, by its
    text, each statement of the subject no sentence rewrites that the analyst
    takes out of the answer; *view* is the analyst's view as a statement. The answers are checked and written as ``answer`` writes them,
    and the proposal then keeps the choices. With *dry_run* nothing is
    written and the result is the one ``answer --dry-run`` gives.

    ``decided`` says whether a decision was written since the proposal: the
    decision of the reply is written after the answers, once (US-8 AC 5).

    The same reply again writes no other round: the draft is built on the
    answer the proposal was written on, so the answers are unchanged, and the
    choices are recorded if a stop left them out (US-4 AC 5).
    """
    set_aside = set_aside or []
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        proposal = load_proposal(theme_id, base_dir)
        if proposal is None:
            raise ValueError(f"no proposal of {theme_id} to confirm: write one first")
        if round != proposal.round + 1:
            raise ValueError(
                f"the reply answers round {round}, and the proposal on file writes "
                f"round {proposal.round + 1}: show the screen again and take the "
                "reply to it"
            )
        chosen = chosen_of(
            proposal, choices, set_aside, set_aside_offered(proposal, base_dir)
        )
        if proposal.chosen is not None and proposal.chosen != chosen:
            raise ValueError(
                f"the proposal of round {round} is confirmed with other choices: "
                "it is not written again"
            )
        if tree.current_round() not in (proposal.round, round):
            raise ValueError(
                f"the tree holds round {tree.current_round()}, past the proposal: "
                "write the proposal again"
            )
        if not dry_run:
            # The check comes before any write of the reply, the marks included.
            require_set_aside(set_aside, base_dir)
        answers = [
            _dump(draft)
            for draft in confirmed_answers(
                tree,
                proposal,
                chosen,
                set_aside,
                None if view is None else AnswerStatement.model_validate(view),
                removed or [],
            )
        ]
        require_no_review(answers, base_dir)
        if dry_run:
            return check_draft(theme_id, answers=answers, base_dir=base_dir)
        # Whether the decision of this reply is written: the steps run again
        # with the same reply after a stop, and it is never written twice.
        decided = len(tree.decisions) > proposal.decisions
        check, written = _checked_round(theme_id, answers, base_dir)
        # A reply that does not pass records no choice, whether or not a stop
        # left its round written.
        if written is None:
            return ConfirmCheck(**check, decided=decided)
        if tree.current_round() == round:
            if check["written"]:
                raise ValueError(
                    f"round {round} is written with other answers than this reply"
                )
        elif check["written"]:
            _save(written, theme_id, base_dir)
            check["round"] += 1
        confirmed = proposal.model_copy(update={"chosen": chosen})
        atomic_write_yaml(proposal_path(theme_id, base_dir), _dump(confirmed))
        return ConfirmCheck(**check, decided=decided)


def join(
    theme_id: str, *, text: str, base_dir: Path = DEFAULT_BASE_DIR
) -> dict[str, Any]:
    """Keep *text*, the answer to the subject said in one go, if it passes the check.

    Only a proposal whose confirmation wrote its round takes one (ADR-0081 10).
    It rests on every statement of the answer to the subject as confirmed, so it
    is checked as a statement of the subject that cites what they cite. With a
    violation nothing is kept and the result holds the ``violations``. It is
    written once: the same text again changes nothing, and another is refused.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        proposal = load_proposal(theme_id, base_dir)
        if (
            proposal is None
            or proposal.chosen is None
            or tree.current_round() != proposal.round + 1
        ):
            raise ValueError(
                f"no round of {theme_id} confirmed from its proposal: the "
                "connected answer is written once the round is confirmed"
            )
        if not proposal.sentences:
            raise ValueError(
                f"the round changed no sentence of the subject of {theme_id}: "
                "there is nothing of it to say in one go"
            )
        if proposal.joined is not None:
            if proposal.joined != text:
                raise ValueError(
                    "the connected answer of this round is written once, and it is "
                    "written already"
                )
            return {"written": True, "violations": []}
        answer = tree.root().current_answer()
        if answer is None:
            raise ValueError(f"{tree.root().id} has no answer to say in one go")
        cites = list(dict.fromkeys(c for s in answer.statements for c in s.cites))
        draft = {
            "node_id": tree.root().id,
            "statements": [{"kind": "claim", "text": text, "cites": cites}],
        }
        check, _ = _checked_round(theme_id, [draft], base_dir)
        if check["violations"]:
            return {
                "written": False,
                "violations": [
                    {
                        k: v
                        for k, v in violation.items()
                        if k not in ("round", "statement")
                    }
                    | {"where": "joined"}
                    for violation in check["violations"]
                ],
            }
        # Validated, not copied: a copy skips the check that the text holds a word,
        # and would write a proposal no load can read.
        joined = RoundProposal.model_validate(
            proposal.model_dump(mode="json") | {"joined": text}
        )
        atomic_write_yaml(proposal_path(theme_id, base_dir), _dump(joined))
        return {"written": True, "violations": []}


def _require_it_fits(
    tree: QuestionTree, proposal: RoundProposal, base_dir: Path
) -> None:
    """Raise unless *proposal* names what *tree* holds and leaves nothing unsaid."""
    root = tree.root()
    for draft in proposal.answers:
        if tree.node(draft.node_id) is root:
            raise ValueError(
                f"answers: {root.id} is the subject, whose sentences go in sentences"
            )
    current = root.current_answer()
    texts = [s.text for s in current.statements] if current else []
    rewritten = [s.replaces for s in proposal.sentences if s.replaces is not None]
    for text in rewritten:
        if texts.count(text) != 1 or rewritten.count(text) != 1:
            raise ValueError(
                f"replaces: {text!r} names one statement of the current answer "
                f"to {root.id}, and one sentence rewrites it"
            )
    for number, sentence in enumerate(proposal.sentences, start=1):
        _require_every_choice(number, sentence, base_dir)
    _require_raised_as_the_tree_says(tree, proposal, base_dir)
    if proposal.sentences:
        reworded = [s.text for s in reworded_kept(tree, proposal)]
        for text in reworded:
            if text not in proposal.spoken_kept:
                raise ValueError(
                    f"spoken_kept: {text!r} stays in the answer to {root.id}, so "
                    "it needs how it is said to the customer"
                )
        for text in proposal.spoken_kept:
            if text not in reworded:
                raise ValueError(
                    f"spoken_kept: {text!r} is not a statement of the answer to "
                    f"{root.id} that stays and is said in other words (one a "
                    "sentence rewrites, or the analyst's view, takes none)"
                )
    cited = set(proposal.design_ids())
    for design_id in proposal.review_advised:
        if design_id not in cited:
            raise ValueError(
                f"review_advised: no statement of the proposal cites {design_id}"
            )
    new = _new_results_left_out(tree, proposal)
    for event_id in new:
        if event_id not in proposal.left_out:
            raise ValueError(
                f"left_out: {event_id} is new below {root.id} and no sentence "
                "cites it, so it needs the reason it is left out"
            )
    for event_id in proposal.left_out:
        if event_id not in new:
            raise ValueError(
                f"left_out: {event_id} is not a new result the sentences leave out"
            )


def _require_raised_as_the_tree_says(
    tree: QuestionTree, proposal: RoundProposal, base_dir: Path
) -> None:
    """Raise unless the sentences raised for another look are the ones that may be.

    Which statement waits on a question analysed since is the command's to say,
    so the proposal rewrites each of them and names no other (US-7 AC 3). A
    statement that seems to say more is a reading, and only a claim nobody
    chose a strength for, and not the analyst's own, is read that way (AC 4).
    """
    root = tree.root()
    current = root.current_answer()
    statements = {s.text: s for s in current.statements} if current else {}
    analysed = {
        found.statement.text: found.node_ids
        for found in analysed_since_of(tree, base_dir)
    }
    rewritten = {s.replaces for s in proposal.sentences}
    for text, node_ids in analysed.items():
        if text not in rewritten:
            raise ValueError(
                f"sentences: {text!r} was left undetermined and {', '.join(node_ids)} "
                "is analysed since, so a sentence rewrites it (raised_for "
                "analysed_since, or a rewrite for a new result)"
            )
    for number, sentence in enumerate(proposal.sentences, start=1):
        raised = sentence.raised_for
        # The model gives a raised sentence a statement to rewrite.
        if raised is None or sentence.replaces is None:
            continue
        if raised.kind is RaisedKind.analysed_since:
            if sentence.replaces not in analysed:
                raise ValueError(
                    f"raised_for: sentence {number} is analysed_since, and changes "
                    f"names no analysed question for {sentence.replaces!r}"
                )
            continue
        replaced = statements[sentence.replaces]
        if replaced.kind is not StatementKind.claim:
            raise ValueError(
                f"raised_for: sentence {number} is says_more, and only a claim "
                "says more than its records"
            )
        if replaced.strength is not None:
            raise ValueError(
                f"raised_for: sentence {number} is says_more, and the analyst "
                "chose the strength of the statement it rewrites"
            )
        if replaced.analyst_view:
            raise ValueError(
                f"raised_for: sentence {number} is says_more, and the statement "
                "it rewrites is the view of the analyst, which is never reworded"
            )


def _require_every_choice(
    number: int, sentence: ProposedSentence, base_dir: Path
) -> None:
    """Raise unless *sentence* holds the choices the analyst can make, and no other.

    A sentence that cites a confirmation without a verdict is suggested at
    most (``designs_without_verdict``, ADR-0079 7), so the screen never offers
    a choice with nothing to write, and never withholds one without that reason.
    """
    capped = designs_without_verdict(sentence.design_ids(), base_dir)
    held = {v.choice for v in sentence.variants}
    for choice in StrengthChoice:
        allowed = not (capped and choice is StrengthChoice.stated)
        if allowed and choice not in held:
            raise ValueError(
                f"variants: sentence {number} needs what {choice.value} would write"
            )
        if not allowed and choice in held:
            raise ValueError(
                f"variants: sentence {number} cites {', '.join(sorted(capped))}, "
                "which has no verdict, so it holds no stated"
            )


def _new_results_left_out(tree: QuestionTree, proposal: RoundProposal) -> list[str]:
    """The results new to the list below the subject that no variant cites."""
    return [
        row.event_id
        for row in left_out_below(tree, proposal)
        if not row.shown_before and row.last_cited_round is None
    ]


def _proposal_violations(
    tree: QuestionTree, proposal: RoundProposal, base_dir: Path
) -> list[dict]:
    """What the check of a draft reports for the proposal, each violation once."""
    below = [_dump(draft) for draft in proposal.answers]
    found: list[dict] = []
    for choice in StrengthChoice:
        picked = [
            choice if sentence.variant(choice) else None
            for sentence in proposal.sentences
        ]
        statements = subject_draft(tree, proposal, picked)
        subject = (
            [{"node_id": tree.root().id, "statements": [_dump(s) for s in statements]}]
            if statements
            else []
        )
        check, _ = _checked_round(proposal.theme_id, [*below, *subject], base_dir)
        found += [v for v in check["violations"] if v not in found]
    return found + _spoken_violations(tree, proposal, base_dir)


def _spoken_violations(
    tree: QuestionTree, proposal: RoundProposal, base_dir: Path
) -> list[dict]:
    """What the check of a draft reports for what the proposal only says.

    Each line is checked as a statement of the subject that cites what the line
    rests on, and a violation names the field that holds the line, not a place
    in an answer: no answer holds it.
    """
    lines = spoken_lines(tree, proposal)
    if not lines:
        return []
    draft = {
        "node_id": tree.root().id,
        "statements": [
            {"kind": "claim", "text": line.text, "cites": line.cites} for line in lines
        ],
    }
    check, _ = _checked_round(proposal.theme_id, [draft], base_dir)
    return [
        {k: v for k, v in violation.items() if k not in ("round", "statement")}
        | {"where": lines[violation["statement"] - 1].where}
        for violation in check["violations"]
    ]


def changes(
    theme_id: str,
    *,
    answers: list[dict] | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """What each answer changed, and what the answers above and below cite. Writes nothing.

    With *answers*, the entries ``answer`` takes, the values are those of the
    tree as that call would leave it: what a skill shows before it writes
    (ADR-0069). The answers are not checked against the journal here.

    ``analysed_since`` holds each statement the answer to the subject on file
    leaves undetermined whose question is analysed now, with the nodes that
    analysed it: the proposal of the round rewrites each of them (US-7 AC 3).
    """
    on_file = load_tree_model(theme_id, base_dir)
    shown = on_file if answers is None else _candidate(theme_id, answers, base_dir).tree
    # Of the answer on file, with drafts too: a draft is not what was left open.
    return changes_of(shown) | {
        "analysed_since": analysed_since_as_json(on_file, base_dir)
    }


def _required(args: argparse.Namespace, name: str) -> str:
    value = getattr(args, name)
    if value is None:
        raise ValueError(f"--{name} is required for {args.command}")
    return value


def _say_where_it_looked(theme_id: str, base_dir: Path) -> None:
    # "No tree" also comes back when the caller stands in another directory,
    # so say which file was looked for.
    looked = tree_path(theme_id, base_dir).resolve()
    print(f"tree_io: no tree at {looked}", file=sys.stderr)


def _get(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    tree = load_tree(args.theme, base_dir=base)
    if not tree:
        _say_where_it_looked(args.theme, base)
    return tree


def _position(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    where = position(args.theme, base_dir=base)
    if where["state"] is WalkState.no_tree:
        _say_where_it_looked(args.theme, base)
    return where


def _report(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    result = report(args.theme, base_dir=base)
    if not result["written"] and result["reasons"][0]["kind"] is ReportStop.no_tree:
        _say_where_it_looked(args.theme, base)
    return result


def _changes(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    if not args.with_answers:
        return changes(args.theme, base_dir=base)
    # Stdin is read only on request: a pipe that never closes would block (see read_payload).
    given = read_payload()
    if not isinstance(given, dict):
        raise ValueError('--with-answers needs {"answers": [...]} on stdin')
    others = sorted(set(given) - {"answers"})
    if others:
        raise ValueError(
            f"--with-answers takes only answers on stdin, not {', '.join(others)}"
        )
    # Without them the command would give what the tree holds, and pass for more.
    if given.get("answers") is None:
        raise ValueError('--with-answers needs {"answers": [...]} on stdin')
    return changes(args.theme, answers=given["answers"], base_dir=base)


def _chat(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    if not args.with_reply:
        return chat(args.theme, base_dir=base)
    # Stdin is read only on request, as for changes --with-answers.
    given = read_payload()
    if not isinstance(given, dict):
        raise ValueError('--with-reply needs {"round": N, "choices": {...}} on stdin')
    return chat(args.theme, reply=given, base_dir=base)


def _render(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    if (args.theme is None) == (args.design is None):
        raise ValueError("render takes exactly one of --theme and --design")
    if args.design is not None:
        if args.upload:
            raise ValueError("--upload goes with render --theme only")
        return render_design(args.design, base_dir=base)
    return render(args.theme, upload=args.upload, base_dir=base)


_Handler = Callable[[argparse.Namespace, Path, dict], Any]

# name -> (handler, whether the command reads a JSON payload from stdin)
_COMMANDS: dict[str, tuple[_Handler, bool]] = {
    "create": (lambda a, base, p: create_tree(base_dir=base, **p), True),
    "add-node": (lambda a, base, p: add_node(a.theme, base_dir=base, **p), True),
    "link": (
        lambda a, base, p: link_design(
            a.theme, _required(a, "node"), _required(a, "design"), base_dir=base
        ),
        False,
    ),
    "link-derived": (
        lambda a, base, p: link_derived_design(
            a.theme, _required(a, "design"), base_dir=base
        ),
        False,
    ),
    "decide": (lambda a, base, p: decide(a.theme, base_dir=base, **p), True),
    "candidates": (lambda a, base, p: candidates(a.theme, base_dir=base), False),
    "candidate": (
        lambda a, base, p: candidate(a.theme, _required(a, "node"), base_dir=base, **p),
        True,
    ),
    "hear": (
        lambda a, base, p: hear(a.theme, _required(a, "node"), base_dir=base, **p),
        True,
    ),
    "copy-hearing": (
        lambda a, base, p: copy_hearing(
            a.theme, _required(a, "node"), _required(a, "design"), base_dir=base
        ),
        False,
    ),
    "revise-root": (lambda a, base, p: revise_root(a.theme, base_dir=base, **p), True),
    "answer": (
        lambda a, base, p: (check_draft if a.dry_run else answer)(
            a.theme, base_dir=base, **p
        ),
        True,
    ),
    "propose": (lambda a, base, p: propose(a.theme, base_dir=base, **p), True),
    "confirm": (
        lambda a, base, p: confirm(a.theme, dry_run=a.dry_run, base_dir=base, **p),
        True,
    ),
    "join": (lambda a, base, p: join(a.theme, base_dir=base, **p), True),
    "get": (_get, False),
    "position": (_position, False),
    "handover": (lambda a, base, p: handover(a.theme, base_dir=base), False),
    "progress": (lambda a, base, p: progress(a.theme, base_dir=base), False),
    "changes": (_changes, False),
    "render": (_render, False),
    "chat": (_chat, False),
    "report": (_report, False),
}

# 3, not 1: 1 stays "the call or a file is wrong", and a caller must
# tell that apart from "rewrite the answer" or "fix what the reason names".
_NOTHING_WRITTEN: dict[str, Callable[[dict], bool]] = {
    "answer": lambda result: bool(result["violations"]),
    "propose": lambda result: bool(result["violations"]),
    "confirm": lambda result: bool(result["violations"]),
    "join": lambda result: not result["written"],
    "decide": lambda result: "violations" in result,
    "report": lambda result: not result["written"],
}


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tree_io")
    parser.add_argument("command", choices=list(_COMMANDS))
    parser.add_argument("--base-dir", default=str(DEFAULT_BASE_DIR))
    parser.add_argument("--theme", default=None)
    parser.add_argument("--node", default=None)
    parser.add_argument("--design", default=None)
    parser.add_argument("--with-answers", action="store_true")
    parser.add_argument("--with-reply", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args(argv)
    base = resolve_base_dir(Path(args.base_dir))
    handler, takes_payload = _COMMANDS[args.command]

    try:
        if args.with_answers and args.command != "changes":
            raise ValueError("--with-answers goes with changes only")
        if args.upload and args.command != "render":
            raise ValueError("--upload goes with render only")
        if args.with_reply and args.command != "chat":
            raise ValueError("--with-reply goes with chat only")
        if args.dry_run and args.command not in ("answer", "confirm"):
            raise ValueError(
                "--dry-run goes with answer and confirm only: no other command "
                "checks without writing"
            )
        payload = read_payload() if takes_payload else {}
        if args.command not in ("create", "render") and args.theme is None:
            raise ValueError(f"--theme is required for {args.command}")
        result = handler(args, base, payload)
    # A payload or a file that cannot be read is the caller's to fix, not a crash.
    except (ValueError, TypeError, YAMLError, OSError) as exc:
        print(f"tree_io: {exc}", file=sys.stderr)
        return 1

    json.dump(result, sys.stdout, ensure_ascii=False, default=str)
    refused = _NOTHING_WRITTEN.get(args.command)
    return 3 if refused is not None and refused(result) else 0


if __name__ == "__main__":
    raise SystemExit(_main())
