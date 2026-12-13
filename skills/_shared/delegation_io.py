"""The writers of the delegation record of a theme (ADR-0085, ADR-0086).

``delegate`` writes the scope the analyst delegated and ``end_delegation`` takes
it back. ``judge`` writes a judgment answered under the scope in force, with its
reason. The record is appended to: a scope that ended stays, and only the last
one is ever in force. The CLI of ``tree_io`` runs all three.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from insight_blueprint.models.common import now_jst
from insight_blueprint.models.delegation import (
    DelegatedGate,
    DelegatedJudgment,
    Delegation,
    DelegationScope,
    DelegationState,
    ScopeChanged,
)
from insight_blueprint.models.precheck import scope_changes
from insight_blueprint.models.tree import QuestionTree
from skills._shared._atomic import atomic_write_yaml, write_lock
from skills._shared.design_io import DEFAULT_BASE_DIR
from skills._shared.design_precheck import precheck_reading
from skills._shared.tree_check import check_reason, reported
from skills._shared.tree_delegation import (
    delegation_path,
    delegation_reading,
    load_delegation,
)
from skills._shared.tree_read import load_tree_model

_GATE_ORDER = {gate: place for place, gate in enumerate(DelegatedGate)}


def _write(record: Delegation, base_dir: Path) -> None:
    saved = record.model_dump(mode="json", exclude_none=True)
    # Read back before it is written: the hook refuses every hand write, so a
    # record that does not read could only be deleted.
    Delegation.model_validate(saved)
    atomic_write_yaml(delegation_path(record.theme_id, base_dir), saved)


def _moment(record: Delegation | None) -> datetime:
    """Now, and never before the scope last delegated started or ended.

    A clock that went back (another machine, a correction) would end a scope
    before it started, or start one before the scope ahead of it ended.
    """
    now = now_jst()
    if record is None:
        return now
    last = record.current()
    return max(now, last.ended_at or last.started_at)


def delegate(
    theme_id: str,
    *,
    gates: list[str],
    until: dict[str, Any],
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Write the scope the analyst delegated, and give back what is delegated now.

    *gates* are the judgments of ``DelegatedGate`` the analyst chose, and
    *until* is where the scope ends: ``{"kind": "subject_answered"}``,
    ``{"kind": "rounds", "rounds": N}`` or ``{"kind": "time", "at": "..."}``.
    A scope still open is ended at the same moment, so one scope is in force.

    Raises ValueError when the theme has no tree or no decision yet, when the
    scope does not read, and when its end is already reached.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        if not tree.decisions:
            # The first decision would count as a round the scope never walked.
            raise ValueError(
                f"Theme '{theme_id}' has no decision yet: no round is walked, "
                "so nothing is delegated"
            )
        record = load_delegation(theme_id, base_dir)
        now = _moment(record)
        scope = DelegationScope.model_validate(
            {"gates": gates, "until": until, "started_at": now}
        )
        if scope.until.reached(tree, now, now):
            raise ValueError(
                f"until: {scope.until.model_dump(mode='json')} is already reached, "
                "so nothing would be delegated"
            )
        scope.gates.sort(key=_GATE_ORDER.__getitem__)
        scopes = [] if record is None else record.scopes
        if scopes and scopes[-1].ended_at is None:
            scopes[-1].ended_at = now
        _write(Delegation(theme_id=theme_id, scopes=[*scopes, scope]), base_dir)
        return delegation_reading(tree, base_dir)


def end_delegation(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict[str, Any]:
    """Take the delegated judgments back, and give back what is delegated now.

    Ending what already ended, or what was never delegated, writes nothing. A
    scope that reached its own end stays finished, so the record still tells a
    scope that ran out apart from one the analyst stopped.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        record = load_delegation(theme_id, base_dir)
        if (
            record is not None
            and record.current().state(tree, now_jst()) is DelegationState.active
        ):
            record.current().ended_at = _moment(record)
            _write(record, base_dir)
        return delegation_reading(tree, base_dir)


def _active_scope(
    record: Delegation | None, tree: QuestionTree, gate: DelegatedGate
) -> tuple[Delegation, DelegationScope]:
    """The record and the scope in force, if it delegates *gate*.

    ValueError says the gate is not delegated now and the analyst is asked.
    """
    if record is not None:
        state = record.current().state(tree, now_jst())
        if state is DelegationState.active and gate in record.current().gates:
            return record, record.current()
    else:
        state = DelegationState.none
    raise ValueError(
        f"the gate {gate.value} is not delegated now (delegation: "
        f"{state.value}): the analyst is asked instead"
    )


def _check_targets(tree: QuestionTree, gate: DelegatedGate, targets: list[str]) -> None:
    """Each target is what the gate names (``DelegatedJudgment`` holds the table)."""
    if gate is DelegatedGate.strength:
        valid = {str(tree.current_round() + 1)}
        what = "the round the confirmation writes"
    elif gate is DelegatedGate.next_question:
        valid = {node.id for node in tree.nodes}
        what = "a node id of the tree"
    else:
        valid = tree.linked_designs()
        what = "a design id linked in the tree"
    for target in targets:
        if target not in valid:
            raise ValueError(
                f"targets: '{target}' is not {what}, which the gate {gate.value} takes"
            )


def _scope_changed(targets: list[str], base_dir: Path) -> list[ScopeChanged]:
    """The designs of *targets* whose scope a fix moved, each with those fixes.

    Read from the record of the precheck, done or stale: a fix is never
    dropped from it, so a design that went stale since is still one whose
    scope changed.
    """
    readings = ((t, precheck_reading(t, base_dir)) for t in targets)
    return [
        ScopeChanged(target=target, changes=scope_changes(reading.precheck))
        for target, reading in readings
        if reading.scope_changed and reading.precheck is not None
    ]


def _next_judgment_id(record: Delegation) -> str:
    # One past the highest, so an id is never reused.
    numbers = [int(j.id.rpartition("-J")[2]) for j in record.judgments()]
    return f"{record.theme_id}-J{max(numbers, default=0) + 1:02d}"


def judge(
    theme_id: str,
    *,
    gate: str,
    targets: list[str],
    reason: dict[str, Any],
    checks: list[dict[str, Any]] | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Write a judgment answered for the analyst, with its reason, and give it back.

    The judgment lands in the scope in force. *targets* are what the gate
    names (see ``DelegatedJudgment``). *checks* are the reviews of the targets
    by an agent that did not write them, as it returned them (ADR-0088 5):
    the check before handing over is written only with one for each design.
    The output adds ``held_back``: the targets whose check did not pass.
    A check before handing over keeps in ``scope_changes`` the fixes that moved
    the scope of a target, read from its precheck; it is refused when it names
    such a target and ``scope_fix`` is not delegated (ADR-0095 5, 6).
    The reason is checked like a tree
    decision that cites (``tree_check.check_reason``): with any violation
    nothing is written and the result is ``{"violations": [...]}``.

    Raises ValueError when the gate is not delegated now (nothing delegated,
    the scope stopped or finished, or the gate not in it), when the judgment
    or its reason does not read, and when a target does not fit the gate.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        record = load_delegation(theme_id, base_dir)
        record, scope = _active_scope(record, tree, DelegatedGate(gate))
        judgment = DelegatedJudgment.model_validate(
            {
                "id": _next_judgment_id(record),
                "gate": gate,
                "targets": targets,
                "reason": reason,
                "checks": checks or [],
                "created_at": _moment(record),
            }
        )
        _check_targets(tree, judgment.gate, judgment.targets)
        if judgment.gate is DelegatedGate.handover_check:
            # A design a review held back is the analyst's to hand over (ADR-0088 2).
            left = [t for t in judgment.targets if record.left_for_analyst(t)]
            if left:
                raise ValueError(
                    f"targets: {', '.join(left)} is left_for_analyst: a review held "
                    "it back, so the analyst is asked before it is handed over"
                )
            # Read here and never taken from the input: the values before and
            # after are those of the record (ADR-0095 2).
            judgment.scope_changes = _scope_changed(judgment.targets, base_dir)
            if judgment.scope_changes and not scope.fixes_scope:
                # Whatever its review found (ADR-0095 5).
                changed = ", ".join(c.target for c in judgment.scope_changes)
                raise ValueError(
                    f"targets: the scope of {changed} was changed to fit the data "
                    "and scope_fix is not delegated, so the analyst is asked "
                    "before it is handed over"
                )
            # A record that does not read is no record, and its mark is lost with it:
            # the check takes a design only once its precheck is done.
            not_done = [
                t
                for t in judgment.targets
                if precheck_reading(t, base_dir).state != "done"
            ]
            if not_done:
                raise ValueError(
                    f"targets: the precheck of {', '.join(not_done)} is not done, "
                    "so it is neither reviewed nor handed over yet"
                )
        scope.judgments.append(judgment)
        # Read back before any journal is read, so a malformed cite never reaches a path.
        record = Delegation.model_validate(record.model_dump(mode="json"))
        found = check_reason(tree, judgment.reason, base_dir)
        if found:
            return {"violations": [reported(v) for v in found]}
        _write(record, base_dir)
        # Which targets a check held back is read here, so the procedure goes
        # by this output and never by the reviewer's words (ADR-0088 2, ADR-0089 2).
        held_back = [c.target for c in judgment.checks if not c.passed]
        return judgment.model_dump(mode="json") | {"held_back": held_back}
