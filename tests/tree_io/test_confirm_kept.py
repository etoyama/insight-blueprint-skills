"""Tests of ``tree_io confirm`` for the statements of before (Epic 38, Story 38.8, US-7).

A sentence raised for another look may be left unchosen, and the statement it
would rewrite then stays (ADR-0078 15). A statement no sentence rewrites
leaves the answer only when the reply names it in ``removed`` (AC 1, AC 2).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import proposal_io, tree_io
from skills._shared.tree_proposal import load_proposal
from tests import _strength_tree as gym
from tests.tree_io.test_confirm import CHOICES, _confirm, _texts

NEW = [
    "入会から間もない月の退会が、それ以降の月より多い",
    "季節による偏りは、まだ数えていない",
]


@pytest.fixture
def proposed(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    gym.build_with_proposal(base)
    return base


@pytest.fixture
def raised(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    gym.build_with_raised(base)
    return base


class TestASentenceRaisedForAnotherLook:
    def test_left_unchosen_the_statement_it_would_rewrite_stays(
        self, raised: Path
    ) -> None:
        _confirm(raised, choices={"1": "suggested", "2": "stated"})

        assert _texts(raised) == [
            *NEW,
            gym.KEPT,
            gym.OVERSAID,
            gym.OPEN,
            "入会直後に声をかけた会員は、翌月も利用が続いていた",
        ]

    def test_the_proposal_keeps_none_for_it(self, raised: Path) -> None:
        _confirm(raised, choices={"1": "suggested", "2": "stated"})

        proposal = load_proposal(gym.THEME, raised)
        assert proposal is not None and proposal.chosen is not None
        assert [c and c.value for c in proposal.chosen] == [
            "suggested",
            "stated",
            None,
            None,
        ]

    def test_chosen_it_is_rewritten_like_any_other(self, raised: Path) -> None:
        _confirm(raised, choices=CHOICES | {"3": "stated", "4": "undetermined"})

        assert _texts(raised)[2:] == [
            gym.KEPT,
            "週に1回より少ない会員の退会が多いかは、まだ言えない",
            "料金プランによる退会の差は小さい",
            "入会直後に声をかけた会員は、翌月も利用が続いていた",
        ]

    def test_a_sentence_for_a_new_result_still_needs_its_choice(
        self, raised: Path
    ) -> None:
        with pytest.raises(ValueError, match="sentence 1 has no choice"):
            _confirm(raised, choices={"2": "stated"})


class TestAStatementTakenOutOfTheAnswer:
    def test_without_a_word_of_the_analyst_every_kept_statement_stays(
        self, proposed: Path
    ) -> None:
        _confirm(proposed)

        assert gym.KEPT in _texts(proposed)

    def test_a_statement_named_in_removed_leaves_the_answer(
        self, proposed: Path
    ) -> None:
        _confirm(proposed, removed=[gym.KEPT])

        assert _texts(proposed) == [
            *NEW,
            "入会直後に声をかけた会員は、翌月も利用が続いていた",
            "料金プランで退会に差があるかは、まだ言えない",
        ]

    def test_a_statement_a_sentence_rewrites_cannot_be_removed(
        self, proposed: Path
    ) -> None:
        with pytest.raises(ValueError, match="removed"):
            _confirm(proposed, removed=[gym.EARLY])

    def test_a_text_the_answer_does_not_hold_is_refused(self, proposed: Path) -> None:
        with pytest.raises(ValueError, match="removed"):
            _confirm(proposed, removed=["利用の頻度が低い会員ほど退会する"])

    def test_the_last_statement_of_the_answer_cannot_be_removed(
        self, tmp_path: Path
    ) -> None:
        # An answer holds a statement or more, and is never withdrawn.
        base = tmp_path / ".insight"
        gym.build(base)
        proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal_below_only())

        with pytest.raises(ValueError, match="no statement"):
            _confirm(base, choices={}, removed=[gym.EARLY, gym.KEPT])

    def test_the_view_written_with_it_is_a_statement_that_stays(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path / ".insight"
        gym.build(base)
        proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal_below_only())
        view = {
            "kind": "claim",
            "text": "休会の制度は試す価値があると見ている",
            "cites": ["GYM-H04-E01"],
            "analyst_view": True,
        }

        _confirm(base, choices={}, removed=[gym.EARLY, gym.KEPT], view=view)

        assert _texts(base) == ["休会の制度は試す価値があると見ている"]

    def test_a_round_that_changes_only_answers_below_can_remove_one(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path / ".insight"
        gym.build(base)
        proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal_below_only())

        _confirm(base, choices={}, removed=[gym.KEPT])

        assert _texts(base) == [gym.EARLY]

    def test_the_same_reply_again_adds_no_round(self, proposed: Path) -> None:
        _confirm(proposed, removed=[gym.KEPT])
        again = _confirm(proposed, removed=[gym.KEPT])

        assert again["written"] == []
        assert tree_io.load_tree_model(gym.THEME, proposed).current_round() == 2

    def test_another_removal_after_the_confirmation_is_refused(
        self, proposed: Path
    ) -> None:
        _confirm(proposed)

        with pytest.raises(ValueError, match="other answers"):
            _confirm(proposed, removed=[gym.KEPT])

    def test_the_removed_claim_is_reported_as_weakened(self, proposed: Path) -> None:
        checked = _confirm(proposed, removed=[gym.KEPT], dry_run=True)

        (subject,) = [
            c for c in checked["statement_changes"] if c["node_id"] == gym.ROOT
        ]
        assert {"before": {"kind": "claim", "text": gym.KEPT, "cites": ["GYM-H01-E02"]},
                "after": None} in subject["weakened"]  # fmt: skip
