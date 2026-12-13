"""Tests of ``tree_io handover``: the designs a delegated check left for the analyst (ADR-0088 2, 3).

When the check before handing over is delegated, an agent that did not write the
designs reviews them, and a design with a point on the denominator, the grain or
the primary metric is not handed over. ``left_for_analyst`` names those designs
from the record, so the walk never reviews them again and asks the analyst.
Synthetic data only.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import design_io, tree_io
from skills._shared.delegation_io import delegate, end_delegation
from tests.tree_io._support import (
    ALL_GATES,
    _add,
    _design,
    _judged,
    passing_checks,
    prechecked,
)

_ON_THE_GRAIN = {"text": "粒度が予約1件と本1冊で混ざっている", "touches": ["grain"]}


@pytest.fixture
def two_designed(tree: Path) -> Path:
    """LIB-H01 on LIB-Q02 and LIB-H02 on LIB-Q03, handed over together, every gate delegated."""
    for node_id in ("LIB-Q02", "LIB-Q03"):
        _add(tree, question=f"{node_id} の問い")
        design_id = _design(tree)
        prechecked(tree, design_id)
        tree_io.link_design("LIB", node_id, design_id, base_dir=tree)
    tree_io.decide(
        "LIB",
        kind="start",
        node_id="LIB-Q02",
        with_node_ids=["LIB-Q03"],
        reason="互いの結果を待たない",
        base_dir=tree,
    )
    delegate(
        "LIB", gates=ALL_GATES, until={"kind": "rounds", "rounds": 5}, base_dir=tree
    )
    return tree


def _checks(flagged: str | None) -> list[dict]:
    checks = passing_checks("handover_check", ["LIB-H01", "LIB-H02"])
    for check in checks:
        if check["target"] == flagged:
            check["points"] = [_ON_THE_GRAIN]
    return checks


def _left(base: Path) -> list[str]:
    return tree_io.handover("LIB", base_dir=base)["left_for_analyst"]


class TestTheDesignsLeftForTheAnalyst:
    def test_nothing_is_left_before_a_review(self, two_designed: Path) -> None:
        assert _left(two_designed) == []

    def test_a_design_whose_review_touched_what_is_counted_is_left(
        self, two_designed: Path
    ) -> None:
        _judged(
            two_designed, "handover_check", ["LIB-H01", "LIB-H02"], _checks("LIB-H02")
        )

        assert _left(two_designed) == ["LIB-H02"]
        assert tree_io.handover("LIB", base_dir=two_designed)["design_ids"] == [
            "LIB-H01",
            "LIB-H02",
        ]

    def test_a_review_that_passed_leaves_nothing(self, two_designed: Path) -> None:
        _judged(two_designed, "handover_check", ["LIB-H01", "LIB-H02"], _checks(None))

        assert _left(two_designed) == []

    def test_a_left_design_the_analyst_handed_over_is_not_left(
        self, two_designed: Path
    ) -> None:
        _judged(
            two_designed, "handover_check", ["LIB-H01", "LIB-H02"], _checks("LIB-H02")
        )
        design_io.transition_status("LIB-H02", "analyzing", two_designed)

        assert _left(two_designed) == []

    def test_it_stays_left_after_the_judgments_are_taken_back(
        self, two_designed: Path
    ) -> None:
        """The analyst reads what was held back, whatever is delegated now."""
        _judged(
            two_designed, "handover_check", ["LIB-H01", "LIB-H02"], _checks("LIB-H02")
        )
        end_delegation("LIB", base_dir=two_designed)

        assert _left(two_designed) == ["LIB-H02"]

    def test_the_round_does_not_reach_its_screen_while_one_is_left(
        self, two_designed: Path
    ) -> None:
        """ADR-0088 3: a round with a design left does not end."""
        _judged(
            two_designed, "handover_check", ["LIB-H01", "LIB-H02"], _checks("LIB-H02")
        )
        design_io.transition_status("LIB-H01", "analyzing", two_designed)

        position = tree_io.position("LIB", base_dir=two_designed)

        assert position["state"] == "in_progress"
        assert "LIB-H02" in position["design_ids"]
        assert position["screen"] is False


class TestALeftDesignIsNeverHandedOverOnADelegatedJudgment:
    def test_a_new_check_before_handing_over_on_it_is_refused(
        self, two_designed: Path
    ) -> None:
        _judged(
            two_designed, "handover_check", ["LIB-H01", "LIB-H02"], _checks("LIB-H02")
        )

        with pytest.raises(ValueError, match="left_for_analyst"):
            _judged(two_designed, "handover_check", ["LIB-H02"])
        assert _left(two_designed) == ["LIB-H02"]
