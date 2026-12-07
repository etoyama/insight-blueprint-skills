"""Tests of ``tree_io position`` (Epic 38 US-4 AC 1, AC 2): when the strength screen is shown.

The walk shows the screen once every analysis the last decision names has run,
and either one waits for its reflection or the proposal of this decision is not
confirmed yet. A confirmation, and an analysis whose check of the computation
found a difference, are asked one by one before it (ADR-0078 9, 10).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.proposal import RoundProposal
from skills._shared import design_check, design_io, design_journal, tree_io
from skills._shared._atomic import atomic_write_yaml
from skills._shared.tree_io import load_tree_model
from skills._shared.tree_proposal import proposal_path
from tests.test_design_check import _payload, _save_result
from tests.tree_io._support import _add, _design


@pytest.fixture
def started(tree: Path) -> Path:
    """LIB-Q02 under the root, named by the start decision."""
    _add(tree)
    tree_io.decide(
        "LIB", kind="start", node_id="LIB-Q02", reason="最初に", base_dir=tree
    )
    (tree / "notebooks").mkdir(exist_ok=True)
    return tree


def _exploration(base: Path, node_id: str = "LIB-Q02") -> str:
    design_id = design_io.create_design(
        theme_id="LIB",
        title="期限切れの数",
        analysis_intent="exploratory",
        exploration_question="期限切れは月にいくつあるか",
        exploration_background="まだ数えていない",
        base_dir=base,
    )["id"]
    tree_io.link_design("LIB", node_id, design_id, base_dir=base)
    design_io.transition_status(design_id, "analyzing", base_dir=base)
    return design_id


def _confirmation(base: Path, node_id: str = "LIB-Q02") -> str:
    design_id = _design(base)
    tree_io.link_design("LIB", node_id, design_id, base_dir=base)
    design_io.transition_status(design_id, "analyzing", base_dir=base)
    return design_id


def _result(base: Path, design_id: str) -> None:
    design_journal.append_journal_event(
        design_id, {"type": "evidence", "content": "期限切れは月に34件"}, base
    )


def _screen(base: Path) -> tuple[bool, list[str]]:
    position = tree_io.position("LIB", base_dir=base)
    return position["screen"], position["ask_first"]


class TestTheScreenIsShownOnceEveryAnalysisHasRun:
    def test_an_exploration_whose_result_waits_shows_the_screen(
        self, started: Path
    ) -> None:
        _result(started, _exploration(started))

        assert _screen(started) == (True, [])

    def test_an_analysis_still_running_holds_the_screen(self, started: Path) -> None:
        _result(started, _exploration(started))
        _exploration(started)

        assert _screen(started) == (False, [])

    def test_a_node_the_decision_names_without_a_design_holds_the_screen(
        self, started: Path
    ) -> None:
        _add(started, question="LIB-Q03 の問い")
        tree_io.decide(
            "LIB",
            kind="deepen",
            node_id="LIB-Q02",
            with_node_ids=["LIB-Q03"],
            reason="2つを並べて調べる",
            base_dir=started,
        )
        _result(started, _exploration(started))

        assert _screen(started) == (False, [])

    def test_an_analysis_made_before_the_decision_does_not_hold_the_screen(
        self, started: Path
    ) -> None:
        """Its node counts as undesigned, and the walk carries the analysis to its end."""
        _result(started, _exploration(started))
        tree_io.decide(
            "LIB", kind="deepen", node_id="LIB-Q02", reason="続ける", base_dir=started
        )
        position = tree_io.position("LIB", base_dir=started)
        assert position["undesigned_node_ids"] == ["LIB-Q02"]

        assert (position["screen"], position["ask_first"]) == (True, [])

    def test_a_round_whose_analyses_are_all_stopped_shows_no_screen(
        self, started: Path
    ) -> None:
        design_id = _exploration(started)
        design_journal.stop_analysis(design_id, "先に数え方を決める", started)

        assert _screen(started) == (False, [])

    def test_a_finished_round_without_a_confirmed_proposal_shows_the_screen(
        self, started: Path
    ) -> None:
        """The second half of ADR-0078 10: a round of confirmations alone."""
        design_id = _confirmation(started)
        _result(started, design_id)
        design_io.transition_status(design_id, "supported", base_dir=started)

        assert _screen(started) == (True, [])

    def test_before_any_decision_there_is_no_screen_to_say(self, tree: Path) -> None:
        assert "screen" not in tree_io.position("LIB", base_dir=tree)


class TestWhatIsAskedBeforeTheScreen:
    def test_a_confirmation_whose_result_waits_is_asked_first(
        self, started: Path
    ) -> None:
        confirmation = _confirmation(started)
        _result(started, confirmation)
        _result(started, _exploration(started))

        assert _screen(started) == (False, [confirmation])

    def test_an_exploration_whose_check_found_a_difference_is_asked_first(
        self, started: Path
    ) -> None:
        design_id = _exploration(started)
        _result(started, design_id)
        _save_result(started, design_id)
        differs = {"result": "differs", "note": "母集団が違う", "cell": "extract"}
        design_check.record_check(
            design_id,
            _payload(started, design_id, without=("criterion",), population=differs),
            started,
        )

        assert _screen(started) == (False, [design_id])

    def test_an_exploration_whose_check_agrees_is_not_asked_first(
        self, started: Path
    ) -> None:
        design_id = _exploration(started)
        _result(started, design_id)
        _save_result(started, design_id, {"metrics": {}, "figures": []})
        design_check.record_check(
            design_id, _payload(started, design_id, without=("criterion",)), started
        )

        assert _screen(started) == (True, [])


class TestAConfirmedProposal:
    @staticmethod
    def _proposal(base: Path, round_: int, *, confirmed: bool) -> None:
        claim = {
            "kind": "claim",
            "text": "期限切れは月に34件ある",
            "cites": ["LIB-H01-E01"],
        }
        proposal = RoundProposal(
            theme_id="LIB",
            round=round_,
            decisions=len(load_tree_model("LIB", base).decisions),
            sentences=[
                {
                    "variants": [{"choice": "suggested", "statements": [claim | {"strength": "suggested"}], "spoken": "話す"}],
                    "proposed_strength": "suggested",
                    "reason": "1か月分しか数えていない",
                }
            ],
            chosen=["suggested"] if confirmed else None,
        )  # fmt: skip
        atomic_write_yaml(
            proposal_path("LIB", base),
            proposal.model_dump(mode="json", exclude_none=True),
        )

    @pytest.fixture
    def finished(self, started: Path) -> Path:
        design_id = _confirmation(started)
        _result(started, design_id)
        design_io.transition_status(design_id, "supported", base_dir=started)
        return started

    def test_its_confirmation_takes_the_screen_away(self, finished: Path) -> None:
        self._proposal(finished, 0, confirmed=True)

        assert _screen(finished) == (False, [])

    def test_a_proposal_not_confirmed_keeps_the_screen(self, finished: Path) -> None:
        self._proposal(finished, 0, confirmed=False)

        assert _screen(finished) == (True, [])

    def test_one_confirmed_for_an_earlier_decision_keeps_the_screen(
        self, finished: Path
    ) -> None:
        self._proposal(finished, 0, confirmed=True)
        tree_io.answer(
            "LIB",
            answers=[{"node_id": "LIB-Q02", "statements": [{"kind": "claim", "text": "期限切れは月に34件ある", "cites": ["LIB-H01-E01"]}]}],
            base_dir=finished,
        )  # fmt: skip
        tree_io.decide(
            "LIB", kind="deepen", node_id="LIB-Q02", reason="続けて", base_dir=finished
        )
        design_id = _confirmation(finished)
        _result(finished, design_id)
        design_io.transition_status(design_id, "supported", base_dir=finished)

        assert _screen(finished) == (True, [])

    def test_one_confirmed_without_an_answer_keeps_the_screen_of_the_next_decision(
        self, finished: Path
    ) -> None:
        """Every result was set aside, so the round did not move (ADR-0078 10)."""
        self._proposal(finished, 0, confirmed=True)
        tree_io.decide(
            "LIB", kind="deepen", node_id="LIB-Q02", reason="続けて", base_dir=finished
        )
        design_id = _confirmation(finished)
        _result(finished, design_id)
        design_io.transition_status(design_id, "supported", base_dir=finished)

        assert _screen(finished) == (True, [])
