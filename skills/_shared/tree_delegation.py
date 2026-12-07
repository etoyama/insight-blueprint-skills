"""The delegation record of a theme on disk, and what is delegated now (ADR-0086).

``.insight/themes/{theme_id}_delegation.yaml`` is written by ``tree_io delegate``,
``tree_io end-delegation`` and ``tree_io judge`` only (``delegation_io``). Nothing here writes: the
position of the walk, those commands and every writer of a mark read the record
through these functions, so every one of them says the same of it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import ValidationError

from insight_blueprint.models.common import THEME_ID_PATTERN, now_jst
from insight_blueprint.models.delegation import (
    DelegatedGate,
    Delegation,
    DelegationState,
)
from insight_blueprint.models.tree import QuestionTree
from skills._shared.design_io import DEFAULT_BASE_DIR, read_yaml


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
) -> None:
    """Raise unless the mark ``delegated: judgment_id`` may be written on *target* now.

    The one door of every writer of a mark (ADR-0086 5): the delegation record
    of the theme of *tree* holds the judgment, in the scope last delegated,
    that scope is in force, the judgment is of *gate*, and *target* is one of
    its targets. A record marked on any other terms would name a reason that
    was never written for it.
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
