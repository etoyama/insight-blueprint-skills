"""Tests of what the page and the chat say once the round is confirmed (Epic 38 US-8 AC 1-3).

The page keeps how the chosen answer is said, what cannot be said yet and the
expected questions with the answer of the chosen strength, until the next
proposal replaces them. The connected answer is added once it passed its
check. The chat says the answer to the subject in full, each answer below by
how many of its statements changed, and every statement said less strongly in
full; it says the connected answer with the same words as the page.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import proposal_io, tree_io
from skills._shared.strength_words import (
    CONFIRMED_HEAD,
    JOINED_HEAD,
    REMOVED_HEAD,
    SPOKEN_ANSWER_HEAD,
    WEAKENED_HEAD,
    statement_line,
)
from tests import _strength_tree as gym
from tests._tree_page import by_id, parse, squash

CHOICES = {"1": "suggested", "2": "stated", "3": "undetermined"}
JOINED = (
    "退会を減らす施策を先に試すかは、まだ決めきれません。"
    "入会から間もない会員の退会が多いようで、声をかけた会員は利用が続いていました。"
)
# How the answer is said with CHOICES, in the order of its statements.
SPOKEN = [
    "退会は、入会から間もない月に多そうです。季節による偏りは、まだ数えていません。",
    gym.KEPT_SPOKEN,
    "入会直後に声をかけた会員は、翌月も利用が続いていました。",
    "料金プランで退会に差があるかは、まだ言えません。",
]


def _confirmed(base: Path, choices: dict[str, str] = CHOICES) -> Path:
    gym.build_with_proposal(base)
    proposal_io.confirm(gym.THEME, round=2, choices=choices, base_dir=base)
    tree_io.render(gym.THEME, base_dir=base)
    return base


@pytest.fixture
def confirmed(tmp_path: Path) -> Path:
    return _confirmed(tmp_path / ".insight")


def _html(base: Path) -> str:
    return Path(tree_io.render(gym.THEME, base_dir=base)["path"]).read_text("utf-8")


def _section(base: Path):
    return by_id(parse(_html(base)), "strength-confirmed")


def _text(base: Path) -> str:
    return tree_io.chat(gym.THEME, base_dir=base)["text"]


class TestThePageKeepsWhatIsSaidOnceConfirmed:
    def test_it_says_the_answer_with_the_chosen_strengths_in_order(
        self, confirmed: Path
    ) -> None:
        page = squash(_section(confirmed).text())

        assert CONFIRMED_HEAD in page
        assert SPOKEN_ANSWER_HEAD in page
        places = [page.index(line) for line in SPOKEN]
        assert places == sorted(places)

    def test_an_expected_question_gives_the_answer_of_the_chosen_strength_only(
        self, confirmed: Path
    ) -> None:
        page = squash(_section(confirmed).text())

        assert gym.ASKED_LEAVING in page
        assert "見えているのは、翌月も利用が続いていたところまでです。" in page
        assert "声かけの後に利用が続くかも、まだ言えません。" not in page

    def test_what_cannot_be_said_yet_stays(self, confirmed: Path) -> None:
        page = squash(_section(confirmed).text())

        assert gym.SEASON in page
        assert "入会の多い季節と少ない季節に分けて数える" in page

    def test_nothing_on_it_can_be_pressed(self, confirmed: Path) -> None:
        section = _section(confirmed)

        assert not [n for n in section.walk() if n.tag in ("button", "textarea")]
        assert 'id="strength"' not in _html(confirmed)

    def test_the_connected_answer_is_added_once_it_is_kept(
        self, confirmed: Path
    ) -> None:
        assert JOINED_HEAD not in squash(_section(confirmed).text())

        proposal_io.join(gym.THEME, text=JOINED, base_dir=confirmed)
        page = squash(_section(confirmed).text())

        assert JOINED_HEAD in page
        assert JOINED in page
        # The lines as each sentence says them stay below it.
        assert page.index(JOINED) < page.index(SPOKEN[0])

    def test_a_proposal_not_confirmed_shows_none_of_it(self, tmp_path: Path) -> None:
        base = tmp_path / ".insight"
        gym.build_with_proposal(base)

        assert 'id="strength-confirmed"' not in _html(base)


class TestTheChatSaysTheSubjectInFullAndTheRestByCounts:
    def test_every_statement_of_the_subject_is_said_in_full(
        self, confirmed: Path
    ) -> None:
        text = _text(confirmed)
        root = tree_io.load_tree_model(gym.THEME, confirmed).root()
        answer = root.current_answer()
        assert answer is not None

        for statement in answer.statements:
            assert statement_line(statement) in text

    def test_an_answer_below_is_said_by_the_number_of_statements_it_changed(
        self, confirmed: Path
    ) -> None:
        text = _text(confirmed)

        assert (
            "論点 GYM-Q05「休会の制度は退会を減らすか」の答え: 変わった文 1つ。"
            "論点ツリーのページの GYM-Q05 で読めます。"
        ) in text
        assert gym.PAUSE not in text

    def test_it_says_the_answer_with_the_chosen_strengths(
        self, confirmed: Path
    ) -> None:
        text = _text(confirmed)

        places = [text.index(line) for line in SPOKEN]
        assert places == sorted(places)

    def test_the_connected_answer_is_the_one_the_page_says(
        self, confirmed: Path
    ) -> None:
        proposal_io.join(gym.THEME, text=JOINED, base_dir=confirmed)

        text = _text(confirmed)

        assert f"{JOINED_HEAD}\n  {JOINED}" in text

    def test_it_names_no_figure(self, confirmed: Path) -> None:
        assert tree_io.chat(gym.THEME, base_dir=confirmed)["figures"] == []


class TestStatementsSaidLessStronglyAreSaidInFull:
    def test_a_claim_written_as_undetermined_is_said_before_and_after(
        self, tmp_path: Path
    ) -> None:
        base = _confirmed(tmp_path / ".insight", CHOICES | {"1": "undetermined"})
        text = _text(base)

        assert gym.EARLY in text[text.index(WEAKENED_HEAD) :]

    def test_with_none_said_less_strongly_neither_heading_is_said(
        self, confirmed: Path
    ) -> None:
        text = _text(confirmed)

        assert WEAKENED_HEAD not in text
        assert REMOVED_HEAD not in text

    def test_a_kept_statement_taken_out_is_said_as_taken_out(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path / ".insight"
        gym.build_with_proposal(base)
        proposal_io.confirm(
            gym.THEME, round=2, choices=CHOICES, removed=[gym.KEPT], base_dir=base
        )
        text = _text(base)

        assert gym.KEPT in text[text.index(REMOVED_HEAD) :]


class TestTheSubjectAnswerNamesItsOwnRound:
    def test_a_round_that_wrote_only_answers_below_names_the_round_of_the_subject(
        self, tmp_path: Path
    ) -> None:
        """Review of 38.9: the subject kept its answer, so it is not this round's."""
        base = tmp_path / ".insight"
        gym.build(base)
        proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal_below_only())
        proposal_io.confirm(gym.THEME, round=2, choices={}, base_dir=base)

        text = tree_io.chat(gym.THEME, base_dir=base)["text"]

        assert text.splitlines()[0].endswith("（1回目の振り返り）")
