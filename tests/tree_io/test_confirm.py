"""Tests of ``tree_io confirm`` (Epic 38 US-4 AC 3, AC 4, AC 5): the one write of a round.

The reply to the strength screen names a choice for each sentence of the
proposal, the analyses whose result is not used yet, and the analyst's view.
Confirming writes the answers the choices give, and records the choices in
the proposal. Until then only the proposal and the page change.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from skills._shared import design_io, design_journal, proposal_io, tree_io
from skills._shared._atomic import atomic_write_yaml
from skills._shared.tree_proposal import load_proposal, proposal_path
from tests import _strength_tree as gym
from tests.tree_io._support import _run_cli

CHOICES = {"1": "suggested", "2": "stated", "3": "undetermined"}


@pytest.fixture
def proposed(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    gym.build_with_proposal(base)
    return base


def _confirm(base: Path, **over: object) -> dict:
    payload: dict = {"round": 2, "choices": CHOICES} | over
    return proposal_io.confirm(gym.THEME, base_dir=base, **payload)


def _subject(base: Path) -> list[dict]:
    root = tree_io.load_tree_model(gym.THEME, base).root()
    answer = root.current_answer()
    assert answer is not None
    return [s.model_dump(mode="json", exclude_none=True) for s in answer.statements]


def _texts(base: Path, node_id: str = gym.ROOT) -> list[str]:
    answer = tree_io.load_tree_model(gym.THEME, base).node(node_id).current_answer()
    return [s.text for s in answer.statements] if answer else []


def _set_aside(base: Path, design_id: str = "GYM-H02") -> None:
    design_journal.not_used_yet(design_id, "声をかけた店が少ない", base)


class TestConfirmingWritesTheChosenAnswers:
    def test_the_subject_takes_the_statements_of_each_choice(
        self, proposed: Path
    ) -> None:
        result = _confirm(proposed)

        assert result["round"] == 2
        assert _texts(proposed) == [
            "入会から間もない月の退会が、それ以降の月より多い",
            "季節による偏りは、まだ数えていない",
            gym.KEPT,
            "入会直後に声をかけた会員は、翌月も利用が続いていた",
            "料金プランで退会に差があるかは、まだ言えない",
        ]

    def test_a_sentence_keeps_the_strength_chosen_for_it(self, proposed: Path) -> None:
        _confirm(proposed)

        strengths = {s["text"]: s.get("strength") for s in _subject(proposed)}
        assert (
            strengths["入会から間もない月の退会が、それ以降の月より多い"] == "suggested"
        )
        assert (
            strengths["入会直後に声をかけた会員は、翌月も利用が続いていた"] == "stated"
        )

    def test_the_answers_below_are_written_in_the_same_round(
        self, proposed: Path
    ) -> None:
        _confirm(proposed)

        tree = tree_io.load_tree_model(gym.THEME, proposed)
        assert tree.node("GYM-Q05").current_answer().round == 2

    def test_the_proposal_keeps_what_was_chosen(self, proposed: Path) -> None:
        _confirm(proposed)

        proposal = load_proposal(gym.THEME, proposed)
        assert proposal is not None
        assert [c.value if c else None for c in proposal.chosen or []] == [
            "suggested",
            "stated",
            "undetermined",
        ]

    def test_the_view_is_written_as_the_analyst_wrote_it(self, proposed: Path) -> None:
        view = {
            "kind": "claim",
            "text": "退会は入会直後の数か月で決まると見る",
            "cites": ["GYM-H01-E03"],
            "analyst_view": True,
        }
        _confirm(proposed, view=view)

        assert _subject(proposed)[-1] == view


class TestNothingIsWrittenUntilTheReplyFits:
    def test_a_reply_to_another_round_is_refused_with_the_rounds_it_compared(
        self, proposed: Path
    ) -> None:
        with pytest.raises(ValueError, match=r"round 3.*round 2.*again"):
            _confirm(proposed, round=3)
        assert tree_io.load_tree_model(gym.THEME, proposed).current_round() == 1

    def test_a_sentence_without_a_choice_cannot_be_confirmed(
        self, proposed: Path
    ) -> None:
        with pytest.raises(ValueError, match="sentence 2 has no choice"):
            _confirm(proposed, choices={"1": "suggested", "3": "undetermined"})
        assert load_proposal(gym.THEME, proposed).chosen is None

    def test_a_choice_the_sentence_does_not_hold_is_refused(
        self, proposed: Path
    ) -> None:
        with pytest.raises(ValueError, match="sentence 3 holds no stated"):
            _confirm(proposed, choices=CHOICES | {"3": "stated"})

    def test_a_sentence_the_proposal_does_not_hold_is_refused(
        self, proposed: Path
    ) -> None:
        with pytest.raises(ValueError, match="sentence 4"):
            _confirm(proposed, choices=CHOICES | {"4": "stated"})

    def test_an_analysis_under_review_holds_the_round(self, proposed: Path) -> None:
        design_io.transition_status("GYM-H02", "in_review", base_dir=proposed)

        with pytest.raises(ValueError, match="GYM-H02 is in_review"):
            _confirm(proposed)
        assert tree_io.load_tree_model(gym.THEME, proposed).current_round() == 1

    def test_the_check_without_a_write_writes_nothing(self, proposed: Path) -> None:
        result = _confirm(proposed, dry_run=True)

        assert result["statement_changes"]
        assert tree_io.load_tree_model(gym.THEME, proposed).current_round() == 1
        assert load_proposal(gym.THEME, proposed).chosen is None

    def test_the_check_without_a_write_asks_for_no_mark_yet(
        self, proposed: Path
    ) -> None:
        """The view is checked before anything is written, the mark included."""
        result = _confirm(
            proposed,
            choices={"1": "suggested", "3": "undetermined"},
            set_aside=["GYM-H02"],
            dry_run=True,
        )

        assert result["violations"] == []
        assert design_journal.stage_reading("GYM-H02", proposed).not_used is None


class TestAnAnalysisNotUsedYet:
    def test_its_sentences_are_not_written_and_no_answer_cites_it(
        self, proposed: Path
    ) -> None:
        _set_aside(proposed)
        _confirm(
            proposed,
            choices={"1": "suggested", "3": "undetermined"},
            set_aside=["GYM-H02"],
        )

        tree = tree_io.load_tree_model(gym.THEME, proposed)
        cited = {
            cite
            for node in tree.nodes
            if (answer := node.current_answer()) and answer.round == 2
            for s in answer.statements
            for cite in s.cites
        }
        assert not [c for c in cited if c.startswith("GYM-H02-")]
        assert "入会直後に声をかけた会員は、翌月も利用が続いていた" not in _texts(
            proposed
        )

    @pytest.mark.parametrize("dry_run", [False, True])
    def test_one_the_screen_does_not_offer_is_refused_as_the_chat_refuses_it(
        self, proposed: Path, dry_run: bool
    ) -> None:
        """GYM-H03 is cited and finished: the screen offers no way to set it aside."""
        with pytest.raises(ValueError, match="GYM-H03 is not offered on this screen"):
            _confirm(
                proposed,
                choices={"1": "suggested", "2": "stated"},
                set_aside=["GYM-H03"],
                dry_run=dry_run,
            )

    def test_the_proposal_keeps_none_for_the_sentence_not_written(
        self, proposed: Path
    ) -> None:
        _set_aside(proposed)
        _confirm(
            proposed,
            choices={"1": "suggested", "3": "undetermined"},
            set_aside=["GYM-H02"],
        )

        chosen = load_proposal(gym.THEME, proposed).chosen
        assert chosen is not None and chosen[1] is None

    def test_one_without_its_mark_is_refused(self, proposed: Path) -> None:
        with pytest.raises(ValueError, match="GYM-H02.*design_io not-used-yet"):
            _confirm(
                proposed,
                choices={"1": "suggested", "3": "undetermined"},
                set_aside=["GYM-H02"],
            )

    def test_a_choice_for_a_sentence_resting_on_it_is_refused(
        self, proposed: Path
    ) -> None:
        _set_aside(proposed)
        with pytest.raises(ValueError, match="sentence 2 rests on GYM-H02"):
            _confirm(proposed, set_aside=["GYM-H02"])

    def test_a_view_that_cites_it_is_refused(self, proposed: Path) -> None:
        """Review of Story 38.4: the view went in unchecked and cited the result."""
        _set_aside(proposed)
        view = {
            "kind": "claim",
            "text": "声かけが効くと見る",
            "cites": ["GYM-H02-E01"],
            "analyst_view": True,
        }
        with pytest.raises(ValueError, match="view: it cites GYM-H02"):
            _confirm(
                proposed,
                choices={"1": "suggested", "3": "undetermined"},
                set_aside=["GYM-H02"],
                view=view,
            )
        assert tree_io.load_tree_model(gym.THEME, proposed).current_round() == 1

    @pytest.mark.parametrize("choices", [["stated"], {1: "stated"}, {"1": 2}, "stated"])
    def test_choices_of_another_shape_are_refused(
        self, proposed: Path, choices: object
    ) -> None:
        with pytest.raises(ValueError, match="choices: "):
            _confirm(proposed, choices=choices)

    def test_one_the_proposal_does_not_cite_is_refused(self, proposed: Path) -> None:
        with pytest.raises(ValueError, match="GYM-H09"):
            _confirm(proposed, set_aside=["GYM-H09"])


class TestTheSameReplyAgain:
    def test_it_adds_no_round(self, proposed: Path) -> None:
        _confirm(proposed)
        again = _confirm(proposed)

        assert again["written"] == []
        assert tree_io.load_tree_model(gym.THEME, proposed).current_round() == 2

    def test_it_records_the_choices_left_unrecorded_by_a_stop(
        self, proposed: Path
    ) -> None:
        _confirm(proposed)
        proposal = load_proposal(gym.THEME, proposed)
        assert proposal is not None
        atomic_write_yaml(
            proposal_path(gym.THEME, proposed),
            proposal.model_dump(mode="json", exclude={"chosen"}),
        )

        _confirm(proposed)

        assert load_proposal(gym.THEME, proposed).chosen is not None
        assert tree_io.load_tree_model(gym.THEME, proposed).current_round() == 2

    def test_another_reply_with_a_violation_after_a_stop_records_no_choice(
        self, proposed: Path
    ) -> None:
        """The stop left the round written and the choices unrecorded."""
        _confirm(proposed)
        proposal = load_proposal(gym.THEME, proposed)
        assert proposal is not None
        atomic_write_yaml(
            proposal_path(gym.THEME, proposed),
            proposal.model_dump(mode="json", exclude={"chosen"}),
        )
        view = {"kind": "claim", "text": "退会は 987 人と見る", "cites": ["GYM-H01-E01"], "analyst_view": True}  # fmt: skip

        done = _confirm(proposed, choices=CHOICES | {"1": "stated"}, view=view)

        assert done["written"] == []
        assert [v["kind"] for v in done["violations"]] == ["number-not-cited"]
        assert load_proposal(gym.THEME, proposed).chosen is None

    def test_another_reply_after_the_confirmation_is_refused(
        self, proposed: Path
    ) -> None:
        _confirm(proposed)

        with pytest.raises(ValueError, match="confirmed"):
            _confirm(proposed, choices=CHOICES | {"1": "undetermined"})


class TestARoundThatChangesOnlyTheAnswersBelow:
    """The subject keeps its sentences; the answers below are still confirmed once."""

    @pytest.fixture
    def below_only(self, tmp_path: Path) -> Path:
        base = tmp_path / ".insight"
        gym.build(base)
        written = proposal_io.propose(
            gym.THEME, base_dir=base, **gym.proposal_below_only()
        )
        assert written["written"], written
        return base

    def test_the_answer_below_is_written_and_the_subject_stays(
        self, below_only: Path
    ) -> None:
        before = _subject(below_only)

        done = _confirm(below_only, choices={})

        assert [w["node_id"] for w in done["written"]] == ["GYM-Q05"]
        assert done["unchanged"] == [gym.ROOT]
        assert _subject(below_only) == before
        assert _texts(below_only, "GYM-Q05") == [gym.PAUSE]

    def test_a_choice_names_no_sentence(self, below_only: Path) -> None:
        with pytest.raises(ValueError, match="sentence 1 is not one of the 0"):
            _confirm(below_only, choices={"1": "stated"})

    def test_the_view_is_added_to_the_subject(self, below_only: Path) -> None:
        view = {"kind": "claim", "text": "休会の制度から試したい", "cites": ["GYM-H04-E01"], "analyst_view": True}  # fmt: skip

        done = _confirm(below_only, choices={}, view=view)

        assert [w["node_id"] for w in done["written"]] == ["GYM-Q05", gym.ROOT]
        assert _texts(below_only)[-1] == "休会の制度から試したい"

    def test_with_its_analysis_set_aside_nothing_is_written(
        self, below_only: Path
    ) -> None:
        _set_aside(below_only, "GYM-H04")

        done = _confirm(below_only, choices={}, set_aside=["GYM-H04"])

        assert done["written"] == []
        assert _texts(below_only, "GYM-Q05") == []
        assert load_proposal(gym.THEME, below_only).chosen == []


class TestTheCommand:
    def test_it_takes_the_reply_on_stdin(self, proposed: Path) -> None:
        done = _run_cli(
            proposed,
            "confirm",
            "--theme",
            gym.THEME,
            payload={"round": 2, "choices": CHOICES},
        )

        assert done.returncode == 0, done.stderr
        assert json.loads(done.stdout)["round"] == 2

    def test_dry_run_goes_with_confirm(self, proposed: Path) -> None:
        done = _run_cli(
            proposed,
            "confirm",
            "--theme",
            gym.THEME,
            "--dry-run",
            payload={"round": 2, "choices": CHOICES},
        )

        assert done.returncode == 0, done.stderr
        assert tree_io.load_tree_model(gym.THEME, proposed).current_round() == 1

    def test_a_reply_to_another_round_exits_1_and_says_why(
        self, proposed: Path
    ) -> None:
        done = _run_cli(
            proposed,
            "confirm",
            "--theme",
            gym.THEME,
            payload={"round": 3, "choices": CHOICES},
        )

        assert done.returncode == 1
        assert "round 3" in done.stderr
