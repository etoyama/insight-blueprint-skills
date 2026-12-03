"""Tests of ``tree_io join`` (Epic 38 US-8 AC 3): the connected way to say the answer.

Once the round is confirmed, the agent writes one sentence that answers the
subject straight, from every statement of the confirmed answer. It is kept in
the proposal only when it passes the check of a statement of the subject that
cites what that answer cites (ADR-0081 10). It is written once.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.proposal import RoundProposal
from skills._shared import proposal_io
from skills._shared.tree_proposal import load_proposal
from tests import _strength_tree as gym
from tests.tree_io._support import _run_cli

CHOICES = {"1": "suggested", "2": "stated", "3": "undetermined"}
JOINED = (
    "退会を減らす施策を先に試すかは、まだ決めきれません。"
    "入会から間もない会員の退会が多いようで、声をかけた会員は利用が続いていました。"
)
# A number no record of the answer holds.
TOO_MUCH = "声をかければ、退会は 87% 減ります。"


@pytest.fixture
def confirmed(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    gym.build_with_proposal(base)
    proposal_io.confirm(gym.THEME, round=2, choices=CHOICES, base_dir=base)
    return base


def _joined(base: Path) -> str | None:
    proposal = load_proposal(gym.THEME, base)
    assert proposal is not None
    return proposal.joined


class TestTheConnectedAnswerIsKeptOnlyWhenItPasses:
    def test_a_sentence_that_passes_is_kept_in_the_proposal(
        self, confirmed: Path
    ) -> None:
        result = proposal_io.join(gym.THEME, text=JOINED, base_dir=confirmed)

        assert result == {"written": True, "violations": []}
        assert _joined(confirmed) == JOINED

    def test_a_number_no_record_of_the_answer_holds_keeps_nothing(
        self, confirmed: Path
    ) -> None:
        result = proposal_io.join(gym.THEME, text=TOO_MUCH, base_dir=confirmed)

        assert result["written"] is False
        assert [v["where"] for v in result["violations"]] == ["joined"]
        assert _joined(confirmed) is None

    def test_the_command_exits_3_when_it_keeps_nothing(self, confirmed: Path) -> None:
        done = _run_cli(
            confirmed, "join", "--theme", gym.THEME, payload={"text": TOO_MUCH}
        )

        assert done.returncode == 3, done.stderr
        assert _joined(confirmed) is None


class TestItIsWrittenOnceAfterTheConfirmation:
    def test_a_proposal_not_confirmed_takes_none(self, tmp_path: Path) -> None:
        base = tmp_path / ".insight"
        gym.build_with_proposal(base)

        with pytest.raises(ValueError, match="confirmed"):
            proposal_io.join(gym.THEME, text=JOINED, base_dir=base)

    def test_a_round_that_changed_no_sentence_of_the_subject_takes_none(
        self, tmp_path: Path
    ) -> None:
        """Nothing of the subject was said in it, so nothing is said in one go."""
        base = tmp_path / ".insight"
        gym.build(base)
        proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal_below_only())
        proposal_io.confirm(gym.THEME, round=2, choices={}, base_dir=base)

        with pytest.raises(ValueError, match="no sentence of the subject"):
            proposal_io.join(gym.THEME, text=JOINED, base_dir=base)

    def test_the_same_sentence_again_changes_nothing(self, confirmed: Path) -> None:
        proposal_io.join(gym.THEME, text=JOINED, base_dir=confirmed)

        assert proposal_io.join(gym.THEME, text=JOINED, base_dir=confirmed)["written"]
        assert _joined(confirmed) == JOINED

    def test_another_sentence_after_one_is_kept_is_refused(
        self, confirmed: Path
    ) -> None:
        proposal_io.join(gym.THEME, text=JOINED, base_dir=confirmed)

        with pytest.raises(ValueError, match="once"):
            proposal_io.join(gym.THEME, text="別の言い方です。", base_dir=confirmed)
        assert _joined(confirmed) == JOINED


class TestTheProposalHoldsItOnlyOnceConfirmed:
    def test_a_proposal_without_choices_holds_no_connected_answer(
        self, confirmed: Path
    ) -> None:
        proposal = load_proposal(gym.THEME, confirmed)
        assert proposal is not None
        saved = proposal.model_dump(mode="json") | {"chosen": None, "joined": JOINED}

        with pytest.raises(ValueError, match="joined"):
            RoundProposal.model_validate(saved)


class TestASentenceWithNothingInItIsRefused:
    def test_blanks_alone_keep_nothing_and_the_proposal_still_reads(
        self, confirmed: Path
    ) -> None:
        """Review of 38.9: a copy without validation wrote a proposal no load could read."""
        with pytest.raises(ValueError):
            proposal_io.join(gym.THEME, text="   ", base_dir=confirmed)

        assert _joined(confirmed) is None
