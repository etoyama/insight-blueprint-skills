"""``tree_io confirm`` under a delegated judgment (Epic 39 US-4 AC 1, ADR-0086 5).

The dialogue agent chose how far each sentence of the subject is said. Every
statement written from a chosen variant names the judgment; a statement that
stays as it was keeps what it had; the analyst's own view is never written this way.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.delegation import DelegationState
from skills._shared import proposal_io, tree_io
from skills._shared.delegation_io import delegate, end_delegation, judge
from skills._shared.tree_delegation import delegation_reading
from skills._shared.tree_proposal import load_proposal
from tests import _strength_tree as gym
from tests.tree_io._support import _run_cli, passing_checks

CHOICES = {"1": "suggested", "2": "stated", "3": "undetermined"}
REASON = {
    "problem": "各文をどこまで言うか決める",
    "options": ["言い切る", "示唆にとどめる"],
    "deciding_criterion": "記録が支える範囲で言う",
}
# A sentence that says the answer in one go, from the records the answer cites.
JOINED = (
    "退会を減らす施策を先に試すかは、まだ決めきれません。"
    "入会から間もない会員の退会が多いようで、声をかけた会員は利用が続いていました。"
)
VIEW = {
    "kind": "claim",
    "text": "退会は入会直後の数か月で決まると見る",
    "cites": ["GYM-H01-E03"],
    "analyst_view": True,
}


def _judge_strength(base: Path, round_: int = 2) -> str:
    written = judge(
        gym.THEME,
        gate="strength",
        targets=[str(round_)],
        reason=REASON,
        checks=passing_checks("strength", [str(round_)]),
        base_dir=base,
    )
    return written["id"]


def _proposed(tmp_path: Path, until: dict) -> Path:
    base = tmp_path / ".insight"
    gym.build(base)
    tree_io.decide(
        gym.THEME, kind="start", node_id="GYM-Q02", reason="最初に", base_dir=base
    )
    delegate(
        gym.THEME,
        gates=["strength", "next_question"],
        until=until,
        base_dir=base,
    )
    written = proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal())
    assert written["written"], written
    return base


@pytest.fixture
def proposed(tmp_path: Path) -> Path:
    """GYM after round 1, the strength delegated, and the proposal of round 2 on file."""
    return _proposed(tmp_path, {"kind": "rounds", "rounds": 5})


@pytest.fixture
def proposed_until_answered(tmp_path: Path) -> Path:
    """The same, under a scope that ends once the subject is answered."""
    return _proposed(tmp_path, {"kind": "subject_answered"})


def _confirm(base: Path, **over: object) -> dict:
    payload: dict = {"round": 2, "choices": CHOICES} | over
    return proposal_io.confirm(gym.THEME, base_dir=base, **payload)


def _marks(base: Path) -> dict[str, str | None]:
    answer = tree_io.load_tree_model(gym.THEME, base).root().current_answer()
    assert answer is not None
    return {s.text: s.delegated for s in answer.statements}


def _tree_bytes(base: Path) -> bytes:
    return (base / "themes" / "GYM_tree.yaml").read_bytes()


class TestTheStatementsOfAChosenVariantNameTheJudgment:
    def test_every_statement_a_choice_writes_holds_the_mark(
        self, proposed: Path
    ) -> None:
        judgment_id = _judge_strength(proposed)

        _confirm(proposed, delegated=judgment_id)

        assert _marks(proposed) == {
            "入会から間もない月の退会が、それ以降の月より多い": judgment_id,
            "季節による偏りは、まだ数えていない": judgment_id,
            gym.KEPT: None,
            "入会直後に声をかけた会員は、翌月も利用が続いていた": judgment_id,
            "料金プランで退会に差があるかは、まだ言えない": judgment_id,
        }

    def test_the_answers_below_hold_no_mark(self, proposed: Path) -> None:
        _confirm(proposed, delegated=_judge_strength(proposed))

        tree = tree_io.load_tree_model(gym.THEME, proposed)
        below = [
            s
            for n in tree.nodes
            if not n.is_root
            for a in n.answers
            for s in a.statements
        ]
        assert below and all(s.delegated is None for s in below)

    def test_confirmed_by_the_analyst_no_statement_holds_one(
        self, proposed: Path
    ) -> None:
        _confirm(proposed)

        assert set(_marks(proposed).values()) == {None}

    def test_the_proposal_on_file_holds_no_mark(self, proposed: Path) -> None:
        _confirm(proposed, delegated=_judge_strength(proposed))

        assert "delegated" not in (proposed / "themes" / "GYM_proposal.yaml").read_text(
            "utf-8"
        )


class TestOnlyAJudgmentOnRecordMarks:
    def test_an_id_of_no_judgment_is_refused_and_nothing_is_written(
        self, proposed: Path
    ) -> None:
        before = _tree_bytes(proposed)

        with pytest.raises(ValueError, match="tree_io judge"):
            _confirm(proposed, delegated="GYM-J09")
        assert _tree_bytes(proposed) == before
        assert load_proposal(gym.THEME, proposed).chosen is None

    def test_the_check_without_a_write_refuses_it_too(self, proposed: Path) -> None:
        with pytest.raises(ValueError, match="tree_io judge"):
            _confirm(proposed, delegated="GYM-J09", dry_run=True)

    def test_a_judgment_of_another_gate_is_refused(self, proposed: Path) -> None:
        other = judge(
            gym.THEME,
            gate="next_question",
            targets=["GYM-Q02"],
            reason=REASON,
            base_dir=proposed,
        )["id"]

        with pytest.raises(ValueError, match="next_question"):
            _confirm(proposed, delegated=other)

    def test_after_the_analyst_took_the_judgments_back_it_is_refused(
        self, proposed: Path
    ) -> None:
        judgment_id = _judge_strength(proposed)
        end_delegation(gym.THEME, base_dir=proposed)

        with pytest.raises(ValueError, match="asked instead"):
            _confirm(proposed, delegated=judgment_id)

    def test_the_view_of_the_analyst_is_not_written_under_a_judgment(
        self, proposed: Path
    ) -> None:
        before = _tree_bytes(proposed)

        with pytest.raises(ValueError, match="view"):
            _confirm(proposed, delegated=_judge_strength(proposed), view=VIEW)
        assert _tree_bytes(proposed) == before

    def test_a_view_cannot_carry_a_mark_of_its_own(self, proposed: Path) -> None:
        judgment_id = _judge_strength(proposed)

        with pytest.raises(ValueError, match="delegated"):
            _confirm(proposed, view=VIEW | {"delegated": judgment_id})


class TestADelegatedReplyRemovesNothing:
    def test_a_reply_that_removes_a_statement_is_refused(self, proposed: Path) -> None:
        # The judgment of the gate strength chooses how strongly a sentence is
        # said. Dropping a statement the answer holds is not that choice.
        judgment_id = _judge_strength(proposed)
        before = _tree_bytes(proposed)

        with pytest.raises(ValueError, match="removed"):
            _confirm(proposed, delegated=judgment_id, removed=[gym.KEPT])
        assert _tree_bytes(proposed) == before


class TestTheCheckWithoutAWrite:
    def test_it_writes_nothing_and_shows_what_would_change(
        self, proposed: Path
    ) -> None:
        before = _tree_bytes(proposed)

        check = _confirm(proposed, delegated=_judge_strength(proposed), dry_run=True)

        assert check["violations"] == []
        assert gym.ROOT in [w["node_id"] for w in check["written"]]
        assert _tree_bytes(proposed) == before


class TestTheSameReplyAgain:
    def test_with_the_same_judgment_it_writes_nothing_new(self, proposed: Path) -> None:
        judgment_id = _judge_strength(proposed)
        _confirm(proposed, delegated=judgment_id)
        before = _tree_bytes(proposed)

        again = _confirm(proposed, delegated=judgment_id)

        assert again["written"] == []
        assert _tree_bytes(proposed) == before

    def test_without_the_judgment_it_is_another_answer_and_is_refused(
        self, proposed: Path
    ) -> None:
        _confirm(proposed, delegated=_judge_strength(proposed))

        with pytest.raises(ValueError, match="other answers"):
            _confirm(proposed)


ANSWERING = {"1": "stated", "2": "stated", "3": "suggested"}


class TestTheSameReplyAfterTheScopeEnded:
    """The confirm that answers the subject ends its own scope; a stop must not trap it."""

    @pytest.fixture
    def stopped(self, proposed_until_answered: Path) -> tuple[Path, str, str]:
        """The first confirm wrote the round and ended the scope; the proposal lost its choices."""
        base = proposed_until_answered
        judgment_id = _judge_strength(base)
        another = _judge_strength(base)
        path = base / "themes" / "GYM_proposal.yaml"
        before = path.read_bytes()
        _confirm(base, choices=ANSWERING, delegated=judgment_id)
        path.write_bytes(before)
        assert load_proposal(gym.THEME, base).chosen is None
        reading = delegation_reading(tree_io.load_tree_model(gym.THEME, base), base)
        assert reading["state"] is DelegationState.finished
        return base, judgment_id, another

    def test_the_same_reply_records_the_choices_and_writes_no_other_round(
        self, stopped: tuple[Path, str, str]
    ) -> None:
        base, judgment_id, _ = stopped
        tree_before = _tree_bytes(base)

        again = _confirm(base, choices=ANSWERING, delegated=judgment_id)

        assert again["written"] == []
        assert _tree_bytes(base) == tree_before
        assert load_proposal(gym.THEME, base).chosen is not None

    def test_another_judgment_is_refused_as_other_answers(
        self, stopped: tuple[Path, str, str]
    ) -> None:
        base, _, another = stopped

        with pytest.raises(ValueError, match="other answers"):
            _confirm(base, choices=ANSWERING, delegated=another)
        assert load_proposal(gym.THEME, base).chosen is None

    def test_without_the_judgment_it_is_refused_as_other_answers(
        self, stopped: tuple[Path, str, str]
    ) -> None:
        base, _, _ = stopped

        with pytest.raises(ValueError, match="other answers"):
            _confirm(base, choices=ANSWERING)
        assert load_proposal(gym.THEME, base).chosen is None

    def test_a_first_confirm_under_a_stopped_scope_is_still_refused(
        self, proposed_until_answered: Path
    ) -> None:
        base = proposed_until_answered
        judgment_id = _judge_strength(base)
        end_delegation(gym.THEME, base_dir=base)
        before = _tree_bytes(base)

        with pytest.raises(ValueError, match="asked instead"):
            _confirm(base, choices=ANSWERING, delegated=judgment_id)
        assert _tree_bytes(base) == before


class TestAStatementThatStaysKeepsWhatItHad:
    """Round 3 rewrites one sentence; the others were written by the judgment of round 2."""

    REWRITTEN = "料金プランで退会に差があるかは、まだ言えない"
    KEPT_MARKED = [
        "入会から間もない月の退会が、それ以降の月より多い",
        "季節による偏りは、まだ数えていない",
        "入会直後に声をかけた会員は、翌月も利用が続いていた",
    ]

    @pytest.fixture
    def round_3(self, proposed: Path) -> tuple[Path, str]:
        first = _judge_strength(proposed)
        _confirm(proposed, delegated=first)
        tree_io.decide(
            gym.THEME,
            kind="deepen",
            node_id="GYM-Q02",
            reason="続けて見る",
            base_dir=proposed,
        )
        written = proposal_io.propose(
            gym.THEME,
            base_dir=proposed,
            sentences=[
                {
                    "replaces": self.REWRITTEN,
                    "variants": [
                        {
                            "choice": "suggested",
                            "statements": [
                                {
                                    "kind": "claim",
                                    "text": "料金プランによる退会の差は小さい",
                                    "cites": ["GYM-H03-E01"],
                                    "strength": "suggested",
                                }
                            ],
                            "spoken": "料金プランによる退会の差は、小さそうです。",
                        },
                        {
                            "choice": "undetermined",
                            "statements": [
                                {
                                    "kind": "undetermined",
                                    "text": "料金プランで退会に差があるかは、言えない",
                                    "cites": ["GYM-H03-E01"],
                                }
                            ],
                            "spoken": "料金プランで退会に差があるかは、言えません。",
                        },
                    ],
                    "proposed_strength": "suggested",
                    "reason": "検証の判定は出ていない。",
                }
            ],
            spoken_kept={text: f"{text}。" for text in [*self.KEPT_MARKED, gym.KEPT]},
        )
        assert written["written"], written
        return proposed, first

    def test_confirmed_by_the_analyst_the_kept_keep_theirs_and_the_new_holds_none(
        self, round_3: tuple[Path, str]
    ) -> None:
        base, first = round_3

        _confirm(base, round=3, choices={"1": "suggested"})

        marks = _marks(base)
        assert [marks[text] for text in self.KEPT_MARKED] == [first] * 3
        assert marks[gym.KEPT] is None
        assert marks["料金プランによる退会の差は小さい"] is None

    def test_confirmed_by_another_judgment_only_the_new_statement_names_it(
        self, round_3: tuple[Path, str]
    ) -> None:
        base, first = round_3
        second = _judge_strength(base, 3)

        _confirm(base, round=3, choices={"1": "suggested"}, delegated=second)

        marks = _marks(base)
        assert [marks[text] for text in self.KEPT_MARKED] == [first] * 3
        assert marks["料金プランによる退会の差は小さい"] == second


class TestTheCommand:
    def test_it_takes_the_judgment_in_the_reply(self, proposed: Path) -> None:
        judgment_id = _judge_strength(proposed)

        done = _run_cli(
            proposed,
            "confirm",
            "--theme",
            gym.THEME,
            payload={"round": 2, "choices": CHOICES, "delegated": judgment_id},
        )

        assert done.returncode == 0, done.stderr
        assert judgment_id in _marks(proposed).values()

    def test_an_id_of_no_judgment_exits_1(self, proposed: Path) -> None:
        done = _run_cli(
            proposed,
            "confirm",
            "--theme",
            gym.THEME,
            payload={"round": 2, "choices": CHOICES, "delegated": "GYM-J09"},
        )

        assert done.returncode == 1
        assert "tree_io judge" in done.stderr


class TestTheAnswerThatEndedTheScopeIsSaidInOneGo:
    """A confirm that answers the subject ends the scope; join still keeps the answer."""

    def test_join_keeps_the_connected_answer_after_the_scope_finished(
        self, proposed_until_answered: Path
    ) -> None:
        base = proposed_until_answered
        _confirm(base, choices=ANSWERING, delegated=_judge_strength(base))
        reading = delegation_reading(tree_io.load_tree_model(gym.THEME, base), base)
        assert reading["state"] is DelegationState.finished

        result = proposal_io.join(gym.THEME, text=JOINED, base_dir=base)

        assert result == {"written": True, "violations": []}
        proposal = load_proposal(gym.THEME, base)
        assert proposal is not None and proposal.joined == JOINED
