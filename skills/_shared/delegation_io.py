"""The writers of the delegation record of a theme (ADR-0085, ADR-0086).

``delegate`` writes the scope the analyst delegated and ``end_delegation`` takes
it back. The record is appended to: a scope that ended stays, and only the last
one is ever in force. The CLI of ``tree_io`` runs both.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from insight_blueprint.models.common import now_jst
from insight_blueprint.models.delegation import (
    DelegatedGate,
    Delegation,
    DelegationScope,
)
from skills._shared._atomic import atomic_write_yaml, write_lock
from skills._shared.design_io import DEFAULT_BASE_DIR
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

    Ending what already ended, or what was never delegated, writes nothing.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        record = load_delegation(theme_id, base_dir)
        if record is not None and record.current().ended_at is None:
            record.current().ended_at = _moment(record)
            _write(record, base_dir)
        return delegation_reading(tree, base_dir)
