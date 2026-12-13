"""One reflection round of answers on the question tree of a theme (ADR-0099).

``answer`` appends a round when the cited-answer check passes; ``check_draft``
gives the same check and writes nothing (ADR-0075); ``changes`` shows what each
answer changed, with drafts too (ADR-0069). ``proposal_io`` builds its confirm
and join on ``checked_round``. The CLI for these lives in ``tree_io``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, NamedTuple, TypedDict

from pydantic import TypeAdapter

from insight_blueprint.models.common import now_jst
from insight_blueprint.models.tree import Answer, AnswerDraft, QuestionTree
from skills._shared._atomic import write_lock
from skills._shared.design_io import DEFAULT_BASE_DIR
from skills._shared.tree_check import check_tree, reported
from skills._shared.tree_read import (
    analysed_since_as_json,
    changes_of,
    load_tree_model,
    statement_changes_of,
)
from skills._shared.tree_write import checked_tree, dump_model, save_checked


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
        given = payload_answers(theme_id, answers, base_dir)
        check, tree = checked_round(theme_id, given, base_dir)
        if tree is not None and check["written"]:
            save_checked(tree, theme_id, base_dir)
            check["round"] += 1
        return check


class DraftCheck(RoundCheck):
    """What ``check_draft`` gives back: the result of ``answer``, and what may be shown."""

    statement_changes: list[dict[str, Any]] | None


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
    return draft_check(theme_id, payload_answers(theme_id, answers, base_dir), base_dir)


def draft_check(theme_id: str, answers: list[dict], base_dir: Path) -> DraftCheck:
    """What ``check_draft`` gives back for *answers* as ``checked_round`` takes them.

    *answers* are trusted with the marks they hold. ``check_draft`` passes a
    payload through ``payload_answers`` first.
    """
    # No write lock: nothing is written, and each file is replaced whole when it is.
    check, tree = checked_round(theme_id, answers, base_dir)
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


def _parsed(answers: list[dict]) -> list[AnswerDraft]:
    # The payload is JSON a model wrote, so it is parsed before anything reads it.
    return TypeAdapter(list[AnswerDraft]).validate_python(answers)


def payload_answers(theme_id: str, answers: list[dict], base_dir: Path) -> list[dict]:
    """*answers* with the marks the tree holds put back on their statements.

    A statement the current answer of its node holds with a mark, given without
    it, takes that mark. A statement that carries a mark the current answer
    does not hold for it is refused (``_with_the_marks_on_file``). See #397, item 10.
    """
    entries = _parsed(answers)
    tree = load_tree_model(theme_id, base_dir)
    return [dump_model(_with_the_marks_on_file(tree, entry)) for entry in entries]


def _candidate(theme_id: str, answers: list[dict], base_dir: Path) -> _Candidate:
    """The tree as ``answer`` would leave it, not yet checked against the journals.

    The statements are written with the marks they carry in *answers*.
    """
    entries = _parsed(answers)
    tree = load_tree_model(theme_id, base_dir)
    last_round = tree.current_round()
    revision = tree.current_revision().revision
    written, unchanged = _append_round(tree, entries)
    # Checked before the journals are read, so a malformed cite never reaches a path.
    return _Candidate(
        checked_tree(tree, theme_id), last_round, revision, written, unchanged
    )


def _with_the_marks_on_file(tree: QuestionTree, entry: AnswerDraft) -> AnswerDraft:
    """*entry* as a payload may give it: no mark of its own, and none dropped.

    A statement that holds ``delegated`` is refused unless the current answer
    holds that very statement with that mark: the mark is written only from a
    judgment on record. A statement the current answer of the node
    holds with a mark, said again without it, takes that mark: saying an
    answer again neither drops the mark nor writes another round.
    """
    current = tree.node(entry.node_id).current_answer()
    on_file = {s.model_dump_json() for s in (current.statements if current else ())}
    for statement in entry.statements:
        # tree_io get prints the marks on file, and a draft starts from it: a
        # statement given back exactly as it stands brings no mark of its own.
        if (
            statement.delegated is not None
            and statement.model_dump_json() not in on_file
        ):
            raise ValueError(
                f"delegated: a statement of {entry.node_id} holds "
                f"'{statement.delegated}', and the mark is written only by "
                "tree_io confirm: leave delegated out of a statement that changes"
            )
    marked = {
        s.model_copy(update={"delegated": None}).model_dump_json(): s
        for s in (current.statements if current else ())
        if s.delegated is not None
    }
    if not marked:
        return entry
    return AnswerDraft(
        node_id=entry.node_id,
        statements=[marked.get(s.model_dump_json(), s) for s in entry.statements],
    )


def checked_round(
    theme_id: str, answers: list[dict], base_dir: Path
) -> tuple[RoundCheck, QuestionTree | None]:
    """What ``answer`` gives back before it saves, and the tree it would save.

    The tree is ``None`` when a violation refuses the round, and ``written`` is
    then empty. The one path to the violations of an answer, written or not, so
    ``check_draft`` reports what a write would. *answers* are written with
    the marks they hold (``_candidate``).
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
    shown = (
        on_file
        if answers is None
        else _candidate(
            theme_id, payload_answers(theme_id, answers, base_dir), base_dir
        ).tree
    )
    # Of the answer on file, with drafts too: a draft is not what was left open.
    return changes_of(shown) | {
        "analysed_since": analysed_since_as_json(on_file, base_dir)
    }
