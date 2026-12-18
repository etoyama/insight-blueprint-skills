"""The delegation record of a theme on disk, and what is delegated now (ADR-0086).

``.insight/themes/{theme_id}_delegation.yaml`` is written by ``tree_io delegate``,
``tree_io end-delegation`` and ``tree_io judge`` only (``delegation_io``). Nothing here writes: the
position of the walk, those commands and every writer of a mark read the record
through these functions, so every one of them says the same of it.

The checks that a mark may be written sit here too (``require_*``): each
writer of a mark runs its check in its lock, before it writes. The journal
marks are written by ``design_journal``, under this module, so ``design_io``
runs their checks first: design_io -> tree_delegation -> design_journal. A
delegated conclusion also reads the item of the invariants of the check
(``design_check``, which reads nothing of this module; ADR-0103).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from insight_blueprint.models.check import CheckResult
from insight_blueprint.models.common import THEME_ID_PATTERN, now_jst
from insight_blueprint.models.delegation import (
    DelegatedGate,
    DelegatedJudgment,
    Delegation,
    DelegationState,
)
from insight_blueprint.models.journal import RESULT_TYPES, delegated_of
from insight_blueprint.models.tree import QuestionTree, TreeDecisionKind
from skills._shared.design_check import invariants_before_a_conclusion
from skills._shared.design_files import (
    DEFAULT_BASE_DIR,
    load_design,
    read_yaml,
    theme_of,
    validate_id,
)
from skills._shared.design_journal import journal_events
from skills._shared.design_note_check import difference_line
from skills._shared.tree_files import load_tree_model


def delegation_path(theme_id: str, base_dir: Path) -> Path:
    """The one file that holds the delegation record of *theme_id*."""
    # theme_id becomes part of a path, so it is checked before any I/O.
    if not THEME_ID_PATTERN.fullmatch(theme_id):
        raise ValueError(f"Invalid theme_id '{theme_id}': must match [A-Z][A-Z0-9]*")
    return Path(base_dir) / "themes" / f"{theme_id}_delegation.yaml"


def load_delegation(
    theme_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> Delegation | None:
    """The delegation record of *theme_id*; None when nothing was ever delegated."""
    path = delegation_path(theme_id, base_dir)
    saved = read_yaml(path)
    if not saved:
        return None
    try:
        record = Delegation.model_validate(saved)
    # Name the file: the walk reads it at every position, and stops on it.
    except ValidationError as exc:
        raise ValueError(
            f"the delegation record {path.name} does not read; only tree_io "
            f"delegate, end-delegation and judge write it: {exc}"
        ) from exc
    if record.theme_id != theme_id:
        raise ValueError(
            f"theme_id: '{record.theme_id}' does not match the file name ({path.name})"
        )
    return record


def delegation_reading(tree: QuestionTree, base_dir: Path) -> dict[str, Any]:
    """What is delegated in the theme of *tree* now. Writes nothing.

    ``state`` is a ``DelegationState``; ``gates`` are the judgments in force,
    none unless the state is ``active``; ``until`` is where the scope last
    delegated ends, None when nothing was ever delegated.
    """
    record = load_delegation(tree.theme_id, base_dir)
    if record is None:
        return {"state": DelegationState.none, "gates": [], "until": None}
    scope = record.current()
    state = scope.state(tree, now_jst())
    return {
        "state": state,
        "gates": list(scope.gates) if state is DelegationState.active else [],
        "until": scope.until.model_dump(mode="json"),
    }


def require_judgment(
    tree: QuestionTree,
    judgment_id: str,
    gate: DelegatedGate,
    target: str,
    base_dir: Path,
) -> DelegatedJudgment:
    """The judgment *judgment_id*, if the mark ``delegated: judgment_id`` may be written on *target* now.

    The one door of every writer of a mark (ADR-0086 5): the delegation record
    of the theme of *tree* holds the judgment, in the scope last delegated,
    that scope is in force, the judgment is of *gate*, and *target* is one of
    its targets. A record marked on any other terms would name a reason that
    was never written for it. Raises ValueError otherwise.
    """
    record = load_delegation(tree.theme_id, base_dir)
    judgment = None if record is None else record.judgment(judgment_id)
    if record is None or judgment is None:
        raise ValueError(
            f"delegated: the delegation record of {tree.theme_id} holds no "
            f"judgment '{judgment_id}': write the judgment and its reason with "
            "tree_io judge first"
        )
    scope = record.current()
    if judgment not in scope.judgments:
        raise ValueError(
            f"delegated: {judgment_id} was answered under an earlier scope, not "
            "the scope last delegated: write the judgment and its reason with "
            "tree_io judge first"
        )
    state = scope.state(tree, now_jst())
    if state is not DelegationState.active:
        raise ValueError(
            f"delegated: the scope of {judgment_id} is {state.value}, so nothing "
            "is delegated now: the analyst is asked instead"
        )
    if judgment.gate is not gate:
        raise ValueError(
            f"delegated: {judgment_id} is a judgment of the gate "
            f"{judgment.gate.value}, not of {gate.value}: write the judgment and "
            "its reason with tree_io judge first"
        )
    if target not in judgment.targets:
        raise ValueError(
            f"delegated: {target} is not a target of {judgment_id} "
            f"({', '.join(judgment.targets)}): write the judgment and its reason "
            "with tree_io judge first"
        )
    return judgment


def require_endings_judgment(
    design_id: str, judgment_id: str, base_dir: Path
) -> DelegatedJudgment:
    """The judgment of ``endings`` *judgment_id* on *design_id*, in force and not yet used; raise otherwise."""
    validate_id(design_id)
    theme_id = theme_of(design_id)
    if theme_id is None:
        raise ValueError(
            f"delegated: {design_id} names no theme, so no judgment was "
            "delegated for it"
        )
    tree = load_tree_model(theme_id, base_dir)
    judgment = require_judgment(
        tree, judgment_id, DelegatedGate.endings, design_id, base_dir
    )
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
    return judgment


_HELD_BY_REVIEW = frozenset({"in_review", "revision_requested"})


def require_conclusion_mark(
    design_id: str, judgment_id: str, base_dir: Path
) -> DelegatedJudgment:
    """The judgment of ``endings`` *judgment_id*, if a conclusion may name it on *design_id* (ADR-0089); raise otherwise."""
    # A result a review holds is awaiting_reflection too, and the review the
    # analyst asked for has not passed: it is set aside, never concluded.
    if load_design(design_id, base_dir).get("status") in _HELD_BY_REVIEW:
        raise ValueError(
            f"{design_id}: a review of its result holds it, so a delegated "
            "conclusion waits for the review; set it aside with design_io "
            "not-used-yet under a judgment of its own, or ask the analyst"
        )
    judgment = require_endings_judgment(design_id, judgment_id, base_dir)
    _require_a_review_that_passed(judgment, design_id)
    # The review read the result there was when the judgment was written;
    # a result computed again since is one no agent reviewed.
    if _a_result_after(journal_events(design_id, base_dir), judgment.created_at):
        raise ValueError(
            f"delegated: {design_id} holds a result newer than {judgment.id}, "
            "which its result_review never read: have it reviewed and write "
            "a new judgment"
        )
    _require_numbers_that_held(design_id, base_dir)
    return judgment


def _require_numbers_that_held(design_id: str, base_dir: Path) -> None:
    """Raise unless the item of the invariants of *design_id* holds no difference (US-2 AC 6).

    The item the check of the computation would write now: a break left, no
    run of these files, or a base the latest run reads otherwise; and a run of
    local sources not run again yet, which the check runs again first (ADR-0104 8). The reason
    to set the result aside with is the line the check shows for it, so the
    agent copies it and words nothing itself.
    """
    item = invariants_before_a_conclusion(design_id, base_dir)
    if item.result is CheckResult.differs:
        reason = difference_line(item)
        raise ValueError(
            f"delegated: the numbers of the result of {design_id} did not hold, "
            "so a delegated conclusion is not written: write a new judgment and "
            "set it aside with design_io not-used-yet, with this reason as it "
            f"is: {reason}"
        )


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


def require_decision_mark(
    tree: QuestionTree,
    judgment_id: str,
    kind: TreeDecisionKind,
    node_id: str,
    with_node_ids: Sequence[str],
    base_dir: Path,
) -> DelegatedJudgment:
    """The judgment of ``next_question`` *judgment_id*, if a decision on *node_id* may name it; raise otherwise.

    *node_id* and every question of *with_node_ids* are targets of the
    judgment. A ``close`` is never delegated (ADR-0085 5), and one judgment
    gives one decision.
    """
    if kind is TreeDecisionKind.close:
        # ADR-0085 5: closing a question is the analyst's under any scope.
        raise ValueError(
            "delegated: a decision of kind close is never delegated: "
            "the analyst is asked instead"
        )
    gate = DelegatedGate.next_question
    judgment = require_judgment(tree, judgment_id, gate, node_id, base_dir)
    for handed in with_node_ids:
        require_judgment(tree, judgment_id, gate, handed, base_dir)
    made = next((d for d in tree.decisions if d.delegated == judgment_id), None)
    # One judgment gives one decision: a second one would rest on a reason
    # written for the first.
    if made is not None and made.node_id == node_id:
        raise ValueError(
            f"delegated: a decision on {node_id} already names "
            f"{judgment_id}: write the next judgment with tree_io judge first"
        )
    if made is not None:
        raise ValueError(
            f"delegated: the decision on {made.node_id} already names "
            f"{judgment_id}, and one judgment gives one decision: the "
            "questions handed over together go in its with_node_ids. "
            "Ask the analyst, or write a new judgment with tree_io judge"
        )
    return judgment


def require_strength_mark(
    tree: QuestionTree,
    judgment_id: str,
    round: int,  # noqa: A002 - the word of the reply's first line
    *,
    view: object,
    removed: Sequence[str] | None,
    base_dir: Path,
) -> None:
    """Raise unless a reply of round *round* may be confirmed under the judgment of ``strength`` *judgment_id*.

    The analyst's own words are not the agent's to write, nor a statement of
    the answer the agent's to drop: the reply brings no *view* and no
    *removed*. A round already written was checked when it was written, so
    the judgment is not asked for again: the confirm that answers the
    subject can end its own scope, and asking again would trap the same
    reply after a stop.
    """
    if view is not None:
        raise ValueError(
            "view: a round confirmed under a delegated judgment takes no view; "
            "the analyst writes it once back"
        )
    if removed:
        raise ValueError(
            "removed: a round confirmed under a delegated judgment removes no "
            "statement; the judgment chooses how strongly a sentence is said, "
            "and the analyst removes one once back"
        )
    if tree.current_round() != round:
        require_judgment(
            tree, judgment_id, DelegatedGate.strength, str(round), base_dir
        )
