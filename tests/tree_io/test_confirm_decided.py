"""Tests of ``decided`` in the output of ``tree_io confirm`` (Epic 38 US-8 AC 5).

The next decision is taken in the same reply as the strengths and written
after the answers, by ``tree_io decide``. The steps of the confirmation run
again with the same reply after a stop, so ``decided`` says whether a decision
was written since the proposal: the decision is then not written twice.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import design_journal, proposal_io, tree_io
from skills._shared.strength_read import strength_screen_of
from tests import _strength_tree as gym

CHOICES = {"1": "suggested", "2": "stated", "3": "undetermined"}


@pytest.fixture
def started(tmp_path: Path) -> Path:
    """The tree of GYM with a first decision, and the proposal of the round after it."""
    base = tmp_path / ".insight"
    gym.build(base)
    tree_io.decide(
        gym.THEME, kind="start", node_id="GYM-Q02", reason="最初に", base_dir=base
    )
    assert proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal())["written"]
    return base


def _confirm(base: Path) -> dict:
    return proposal_io.confirm(gym.THEME, round=2, choices=CHOICES, base_dir=base)


class TestTheConfirmationSaysWhetherTheDecisionIsWritten:
    def test_no_decision_since_the_proposal_is_not_decided(self, started: Path) -> None:
        assert _confirm(started)["decided"] is False

    def test_a_decision_written_after_the_answers_is_decided_on_the_same_reply(
        self, started: Path
    ) -> None:
        _confirm(started)
        tree_io.decide(
            gym.THEME,
            kind="deepen",
            node_id="GYM-Q02",
            reason="季節による偏りを数える",
            base_dir=started,
        )

        again = _confirm(started)

        assert again["decided"] is True
        assert again["written"] == []

    def test_the_decision_before_the_proposal_is_not_counted(
        self, started: Path
    ) -> None:
        """The start was written before the proposal: it is not this round's."""
        result = proposal_io.confirm(
            gym.THEME, round=2, choices=CHOICES, dry_run=True, base_dir=started
        )

        assert "decided" not in result
        assert _confirm(started)["decided"] is False


class TestADecisionAfterAConfirmationThatWroteNothing:
    """The screen answers the decision of its proposal, and none written after it."""

    @pytest.fixture
    def decided(self, tmp_path: Path) -> Path:
        base = tmp_path / ".insight"
        gym.build(base)
        assert proposal_io.propose(
            gym.THEME, base_dir=base, **gym.proposal_below_only()
        )["written"]
        design_journal.not_used_yet("GYM-H04", "休会の記録が少ない", base)
        done = proposal_io.confirm(
            gym.THEME, round=2, choices={}, set_aside=["GYM-H04"], base_dir=base
        )
        assert done["written"] == []
        tree_io.decide(
            gym.THEME, kind="start", node_id="GYM-Q05", reason="次へ", base_dir=base
        )
        return base

    def test_the_screen_of_choosing_is_gone(self, decided: Path) -> None:
        assert strength_screen_of(gym.THEME, decided) is None

    @pytest.mark.parametrize("upload", [False, True])
    def test_neither_page_shows_it(self, decided: Path, upload: bool) -> None:
        path = tree_io.render(gym.THEME, base_dir=decided, upload=upload)["path"]

        assert 'id="strength"' not in Path(path).read_text("utf-8")

    def test_the_chat_has_no_screen_to_say(self, decided: Path) -> None:
        with pytest.raises(ValueError, match="no proposal of GYM for this round"):
            tree_io.chat(gym.THEME, base_dir=decided)
