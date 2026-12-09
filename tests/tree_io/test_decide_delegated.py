"""``tree_io decide`` under a delegated judgment (Epic 39 US-4 AC 1, ADR-0086 5).

A decision the dialogue agent made for the analyst names the judgment whose
reason says why, and names it only when ``tree_io judge`` wrote that judgment.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import tree_io
from skills._shared.delegation_io import end_delegation
from tests.tree_io._support import _judged, _run_cli


def _decide(base: Path, node_id: str = "LIB-Q02", **over: object) -> dict:
    kwargs: dict = {"kind": "deepen", "node_id": node_id, "reason": "結果を受けて"}
    return tree_io.decide("LIB", base_dir=base, **kwargs | over)


def _decisions(base: Path) -> list[dict]:
    return tree_io.load_tree("LIB", base)["decisions"]


class TestADelegatedDecision:
    def test_the_decision_names_its_judgment(self, delegated: Path) -> None:
        judgment_id = _judged(delegated, "next_question", ["LIB-Q02"])

        decision = _decide(delegated, delegated=judgment_id)

        assert decision["delegated"] == judgment_id
        assert _decisions(delegated)[-1]["delegated"] == judgment_id

    def test_a_decision_of_the_analyst_names_none(self, delegated: Path) -> None:
        assert "delegated" not in _decide(delegated)

    def test_an_id_of_no_judgment_is_refused_and_nothing_is_written(
        self, delegated: Path
    ) -> None:
        before = _decisions(delegated)

        with pytest.raises(ValueError, match="tree_io judge"):
            _decide(delegated, delegated="LIB-J09")
        assert _decisions(delegated) == before

    def test_a_judgment_on_another_question_is_refused(self, delegated: Path) -> None:
        judgment_id = _judged(delegated, "next_question", ["LIB-Q03"])

        with pytest.raises(ValueError, match="not a target"):
            _decide(delegated, delegated=judgment_id)

    def test_a_judgment_of_another_gate_is_refused(self, delegated: Path) -> None:
        judgment_id = _judged(delegated, "endings", ["LIB-H01"])

        with pytest.raises(ValueError, match="endings"):
            _decide(delegated, delegated=judgment_id)

    def test_after_the_analyst_took_the_judgments_back_it_is_refused(
        self, delegated: Path
    ) -> None:
        judgment_id = _judged(delegated, "next_question", ["LIB-Q02"])
        end_delegation("LIB", base_dir=delegated)

        with pytest.raises(ValueError, match="asked instead"):
            _decide(delegated, delegated=judgment_id)

    def test_one_judgment_makes_one_decision_for_a_question(
        self, delegated: Path
    ) -> None:
        judgment_id = _judged(delegated, "next_question", ["LIB-Q02"])
        _decide(delegated, delegated=judgment_id)
        before = _decisions(delegated)

        with pytest.raises(ValueError, match="already"):
            _decide(delegated, delegated=judgment_id)
        assert _decisions(delegated) == before

    def test_a_bundle_is_one_decision_that_names_the_judgment(
        self, delegated: Path
    ) -> None:
        judgment_id = _judged(delegated, "next_question", ["LIB-Q02", "LIB-Q03"])

        _decide(delegated, "LIB-Q02", with_node_ids=["LIB-Q03"], delegated=judgment_id)

        assert [d.get("delegated") for d in _decisions(delegated)] == [
            None,
            judgment_id,
        ]

    def test_one_judgment_makes_no_second_decision_on_another_question(
        self, delegated: Path
    ) -> None:
        # The questions of a bundle go in with_node_ids: a second decision
        # would rest on a reason written for the first.
        judgment_id = _judged(delegated, "next_question", ["LIB-Q02", "LIB-Q03"])
        _decide(delegated, "LIB-Q02", delegated=judgment_id)
        before = _decisions(delegated)

        with pytest.raises(ValueError, match="with_node_ids") as refused:
            _decide(delegated, "LIB-Q03", kind="return", delegated=judgment_id)
        assert "tree_io judge" in str(refused.value)
        assert "analyst" in str(refused.value)
        assert _decisions(delegated) == before

    def test_closing_a_question_is_never_delegated(self, delegated: Path) -> None:
        # ADR-0085 5: the agent stops for it under any scope.
        judgment_id = _judged(delegated, "next_question", ["LIB-Q02"])
        before = _decisions(delegated)

        with pytest.raises(ValueError, match="close"):
            _decide(delegated, kind="close", delegated=judgment_id)
        assert _decisions(delegated) == before

    def test_a_question_handed_over_with_it_is_a_target_too(
        self, delegated: Path
    ) -> None:
        judgment_id = _judged(delegated, "next_question", ["LIB-Q02"])
        before = _decisions(delegated)

        with pytest.raises(ValueError, match="not a target"):
            _decide(delegated, with_node_ids=["LIB-Q03"], delegated=judgment_id)
        assert _decisions(delegated) == before

    def test_the_command_takes_the_judgment_in_its_payload(
        self, delegated: Path
    ) -> None:
        judgment_id = _judged(delegated, "next_question", ["LIB-Q02"])

        done = _run_cli(
            delegated,
            "decide",
            "--theme",
            "LIB",
            payload={
                "kind": "deepen",
                "node_id": "LIB-Q02",
                "reason": "結果を受けて",
                "delegated": judgment_id,
            },
        )

        assert done.returncode == 0, done.stderr
        assert _decisions(delegated)[-1]["delegated"] == judgment_id
