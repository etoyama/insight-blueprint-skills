"""Tests of ``decided`` in the output of ``tree_io confirm`` (Epic 38 US-8 AC 5).

The next decision is taken in the same reply as the strengths and written
after the answers, by ``tree_io decide``. The steps of the confirmation run
again with the same reply after a stop, so ``decided`` says whether a decision
was written since the proposal: the decision is then not written twice.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import tree_io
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
    assert tree_io.propose(gym.THEME, base_dir=base, **gym.proposal())["written"]
    return base


def _confirm(base: Path) -> dict:
    return tree_io.confirm(gym.THEME, round=2, choices=CHOICES, base_dir=base)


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
        result = tree_io.confirm(
            gym.THEME, round=2, choices=CHOICES, dry_run=True, base_dir=started
        )

        assert "decided" not in result
        assert _confirm(started)["decided"] is False
