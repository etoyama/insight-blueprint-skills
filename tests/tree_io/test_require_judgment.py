"""Who may write a mark: only a judgment of the scope in force (Epic 39 US-4, ADR-0086 5).

Every writer of ``delegated`` goes through ``require_judgment`` before it writes,
so a mark always names a judgment and a reason written with ``tree_io judge``.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from insight_blueprint.models.delegation import DelegatedGate
from skills._shared import tree_delegation, tree_io
from skills._shared.delegation_io import delegate, end_delegation
from skills._shared.tree_delegation import require_judgment
from skills._shared.tree_read import load_tree_model
from tests.tree_io._support import ALL_GATES, _judged


def _require(base: Path, judgment_id: str, gate: str, target: str) -> None:
    tree = load_tree_model("LIB", base)
    require_judgment(tree, judgment_id, DelegatedGate(gate), target, base)


class TestRequireJudgment:
    def test_a_judgment_of_the_scope_in_force_may_be_marked(
        self, delegated: Path
    ) -> None:
        judgment_id = _judged(delegated, "endings", ["LIB-H01", "LIB-H02"])

        _require(delegated, judgment_id, "endings", "LIB-H02")

    def test_an_id_the_record_does_not_hold_is_refused(self, delegated: Path) -> None:
        with pytest.raises(ValueError, match="tree_io judge"):
            _require(delegated, "LIB-J09", "endings", "LIB-H01")

    def test_a_theme_that_delegated_nothing_is_refused(self, world: Path) -> None:
        with pytest.raises(ValueError, match="tree_io judge"):
            _require(world, "LIB-J01", "endings", "LIB-H01")

    def test_another_gate_than_the_judgment_is_refused(self, delegated: Path) -> None:
        judgment_id = _judged(delegated, "endings", ["LIB-H01"])

        with pytest.raises(ValueError, match="endings"):
            _require(delegated, judgment_id, "handover_check", "LIB-H01")

    def test_a_target_the_judgment_does_not_name_is_refused(
        self, delegated: Path
    ) -> None:
        judgment_id = _judged(delegated, "endings", ["LIB-H01"])

        with pytest.raises(ValueError, match="LIB-H02"):
            _require(delegated, judgment_id, "endings", "LIB-H02")

    def test_a_judgment_of_a_scope_the_analyst_took_back_is_refused(
        self, delegated: Path
    ) -> None:
        judgment_id = _judged(delegated, "endings", ["LIB-H01"])
        end_delegation("LIB", base_dir=delegated)

        with pytest.raises(ValueError, match="stopped"):
            _require(delegated, judgment_id, "endings", "LIB-H01")

    def test_a_judgment_of_a_scope_that_finished_is_refused(self, world: Path) -> None:
        tree_io.decide(
            "LIB", kind="start", node_id="LIB-Q02", reason="最初に", base_dir=world
        )
        delegate(
            "LIB",
            gates=ALL_GATES,
            until={"kind": "rounds", "rounds": 1},
            base_dir=world,
        )
        judgment_id = _judged(world, "endings", ["LIB-H01"])
        tree_io.decide(
            "LIB", kind="deepen", node_id="LIB-Q02", reason="続ける", base_dir=world
        )

        with pytest.raises(ValueError, match="finished"):
            _require(world, judgment_id, "endings", "LIB-H01")

    def test_a_judgment_of_an_earlier_scope_is_refused(self, delegated: Path) -> None:
        judgment_id = _judged(delegated, "endings", ["LIB-H01"])
        delegate(
            "LIB",
            gates=ALL_GATES,
            until={"kind": "rounds", "rounds": 5},
            base_dir=delegated,
        )

        with pytest.raises(ValueError, match="scope last delegated"):
            _require(delegated, judgment_id, "endings", "LIB-H01")


def test_tree_delegation_does_not_import_tree_read_at_the_top() -> None:
    # tree_read imports tree_delegation: a top-level import back would be a cycle.
    tree = ast.parse(Path(tree_delegation.__file__).read_text(encoding="utf-8"))
    imported = {
        node.module
        for node in tree.body
        if isinstance(node, ast.ImportFrom) and node.module
    }
    assert "skills._shared.tree_read" not in imported
