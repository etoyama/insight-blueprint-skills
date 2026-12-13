"""Tests for a sentence of the proposal raised for another look (Epic 38, Story 38.8).

``raised_for`` says why a statement of the current answer no new result bears
on is offered again: the question it left open is analysed now (the command
says which), or it seems to say more than its records (US-7 AC 3, 4).
Synthetic data only.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from insight_blueprint.models.proposal import ProposedSentence
from skills._shared import design_journal, proposal_io, tree_io
from skills._shared.tree_write import save_checked
from tests.tree_io._support import _finish
from tests.tree_io.test_propose import E1, _sentence

ASKED = "LIB-H01-E02"
PLAIN = "期限切れは152件あった"
MARKED = "期限切れは152件ほどありそうだ"
VIEW = "延長は試す価値があると見ている"
OPEN = "取消を除くと何件かは、まだ決められない"
SAYS_MORE = {"kind": "says_more", "why": "1館の記録しか無い"}
ANALYSED = {"kind": "analysed_since"}


def _claim(text: str, **more: object) -> dict:
    return {"kind": "claim", "text": text, "cites": [E1]} | more


@pytest.fixture
def answered(world: Path) -> Path:
    """The subject answered once: a plain claim, a marked one, a view, an open point."""
    design_journal.append_journal_event(
        "LIB-H01", {"type": "question", "content": "取消は LIB-Q03 で数える"}, world
    )
    done = tree_io.answer(
        "LIB",
        answers=[
            {
                "node_id": "LIB-Q01",
                "statements": [
                    _claim(PLAIN),
                    _claim(MARKED, strength="suggested"),
                    _claim(VIEW, analyst_view=True),
                    {"kind": "undetermined", "text": OPEN, "cites": [ASKED]},
                ],
            }
        ],
        base_dir=world,
    )
    assert not done["violations"], done
    return world


def _propose(base: Path, *sentences: dict) -> dict:
    rewritten = {s.get("replaces") for s in sentences}
    return proposal_io.propose(
        "LIB",
        sentences=list(sentences),
        spoken_kept={
            text: "期限切れのことです。"
            for text in (PLAIN, MARKED, OPEN)
            if text not in rewritten
        },
        base_dir=base,
    )


class TestTheShapeOfRaisedFor:
    def test_a_sentence_that_adds_a_statement_is_not_raised(self) -> None:
        with pytest.raises(ValidationError, match="raised_for"):
            ProposedSentence.model_validate(_sentence(raised_for=SAYS_MORE))

    def test_saying_more_needs_why_it_seems_so(self) -> None:
        with pytest.raises(ValidationError, match="why"):
            ProposedSentence.model_validate(
                _sentence(replaces=PLAIN, raised_for={"kind": "says_more"})
            )

    def test_an_analysed_question_takes_no_why(self) -> None:
        # The command says which question was analysed: nothing to word here.
        with pytest.raises(ValidationError, match="why"):
            ProposedSentence.model_validate(
                _sentence(replaces=OPEN, raised_for=ANALYSED | {"why": "調べた"})
            )


class TestAStatementThatSeemsToSayMore:
    def test_a_claim_without_a_strength_is_raised(self, answered: Path) -> None:
        written = _propose(answered, _sentence(replaces=PLAIN, raised_for=SAYS_MORE))

        assert written["written"], written

    def test_a_claim_whose_strength_was_chosen_is_not_raised(
        self, answered: Path
    ) -> None:
        with pytest.raises(ValueError, match="strength"):
            _propose(answered, _sentence(replaces=MARKED, raised_for=SAYS_MORE))

    def test_a_strength_chosen_on_a_delegated_judgment_is_raised(
        self, answered: Path
    ) -> None:
        """Epic 39 US-3: the analyst did not choose it, so it is offered to them again."""
        tree = tree_io.load_tree_model("LIB", answered)
        answer = tree.root().current_answer()
        assert answer is not None
        for statement in answer.statements:
            if statement.text == MARKED:
                statement.delegated = "LIB-J01"
        save_checked(tree, "LIB", answered)

        written = _propose(answered, _sentence(replaces=MARKED, raised_for=SAYS_MORE))

        assert written["written"], written

    def test_the_view_of_the_analyst_is_not_raised(self, answered: Path) -> None:
        with pytest.raises(ValueError, match="view"):
            _propose(answered, _sentence(replaces=VIEW, raised_for=SAYS_MORE))

    def test_a_statement_that_is_no_claim_is_not_raised(self, answered: Path) -> None:
        with pytest.raises(ValueError, match="claim"):
            _propose(answered, _sentence(replaces=OPEN, raised_for=SAYS_MORE))


class TestAStatementWhoseQuestionIsAnalysed:
    def test_one_the_command_does_not_raise_is_refused(self, answered: Path) -> None:
        # LIB-Q03 is not analysed yet.
        with pytest.raises(ValueError, match="analysed_since"):
            _propose(answered, _sentence(replaces=OPEN, raised_for=ANALYSED))

    def test_one_the_command_raises_is_written(self, answered: Path) -> None:
        _finish(answered, "LIB-H02")

        written = _propose(answered, _sentence(replaces=OPEN, raised_for=ANALYSED))

        assert written["written"], written

    def test_a_proposal_that_leaves_it_as_it_is_is_refused(
        self, answered: Path
    ) -> None:
        _finish(answered, "LIB-H02")

        with pytest.raises(ValueError, match="LIB-Q03"):
            _propose(answered, _sentence())

    def test_a_sentence_that_rewrites_it_for_a_new_result_is_enough(
        self, answered: Path
    ) -> None:
        _finish(answered, "LIB-H02")

        written = _propose(answered, _sentence(replaces=OPEN))

        assert written["written"], written
