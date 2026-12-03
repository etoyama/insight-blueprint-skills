"""Tests for what the strength screen says to the customer (Epic 38, Story 38.7, US-6).

Beside the statements each choice writes, the page lays out how they are
spoken, what the results cannot say yet, how the whole answer to the subject is
spoken, and the questions that are hard to answer. A warning follows the choice
to state a sentence an item bears on. Synthetic data only (``tests._strength_tree``).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.proposal import StrengthChoice
from skills._shared import proposal_io, tree_io
from skills._shared.strength_read import strength_screen_of
from skills._shared.strength_words import (
    NOT_YET_HEAD,
    QUESTION_SET_ASIDE,
    QUESTIONS_HEAD,
    SPOKEN_ANSWER_HEAD,
    SPOKEN_HEAD,
    WRITTEN_HEAD,
)
from skills._shared.tree_words import CHOICE_WORDS, SUBJECT
from tests import _strength_tree as gym
from tests._tree_page import Element, by_id, parse, squash

STATED = CHOICE_WORDS[StrengthChoice.stated]
AGAINST_SUBJECT = f"（分析設計の検証仮説には逆らう結果。{SUBJECT}の答えは支える）"
AGAINST_BELOW = "（分析設計の検証仮説には逆らう結果。この論点の答えは支える）"
AGAINST_OPEN = "（分析設計の検証仮説には逆らう結果）"


@pytest.fixture
def base(tmp_path: Path) -> Path:
    insight = tmp_path / ".insight"
    gym.build_with_proposal(insight)
    return insight


@pytest.fixture
def judged(tmp_path: Path) -> Path:
    """The confirmation is rejected, so sentence 3 can be stated."""
    insight = tmp_path / ".insight"
    gym.build(insight, verdict_of_h03="rejected")
    written = proposal_io.propose(
        gym.THEME, base_dir=insight, **gym.proposal(h03_has_verdict=True)
    )
    assert written["written"], written
    return insight


def _section(base: Path) -> Element:
    html = Path(tree_io.render(gym.THEME, base_dir=base)["path"]).read_text("utf-8")
    return by_id(parse(html), "strength")


def _sentence(section: Element, number: int) -> Element:
    return next(
        e for e in section.walk() if e.attrs.get("data-sentence") == str(number)
    )


def _with(element: Element, attr: str, value: str | None = None) -> list[Element]:
    return [
        e
        for e in element.walk()
        if attr in e.attrs and (value is None or e.attrs[attr] == value)
    ]


def _written(section: Element, number: int, choice: str) -> Element:
    (box,) = _with(_sentence(section, number), "data-written", choice)
    return box


def _after(section: Element, number: int, choice: str) -> str:
    (line,) = _with(_sentence(section, number), "data-after", choice)
    return line.text()


class TestHowASentenceIsSpoken:
    """US-6 AC 1, AC 2."""

    def test_it_stands_right_beside_the_statements_the_choice_writes(
        self, base: Path
    ) -> None:
        box = _written(_section(base), 2, "suggested")
        texts = [squash(child.text()) for child in box.children]

        assert texts[0] == WRITTEN_HEAD
        assert "入会直後に声をかけた会員は、翌月も利用が続いていた" in texts[1]
        assert texts[2:] == [
            SPOKEN_HEAD,
            "入会直後に声をかけた会員は、翌月も利用が続いていたようです。"
            "ただ、声をかけた店は限られています。",
        ]

    def test_it_is_hidden_until_its_choice_is_pressed(self, base: Path) -> None:
        for box in _with(_section(base), "data-written"):
            assert "hidden" in box.attrs

    def test_every_choice_that_can_be_pressed_has_one(self, base: Path) -> None:
        section = _section(base)
        screen = strength_screen_of(gym.THEME, base)
        assert screen is not None

        for sentence in screen.sentences:
            assert set(sentence.spoken) == set(sentence.variants)
            for choice, spoken in sentence.spoken.items():
                assert spoken in _written(section, sentence.number, choice).text()


class TestTheWarningOfStating:
    """US-6 AC 4: decided by which sentence an item bears on, and by nothing else."""

    def test_stating_a_sentence_an_item_bears_on_warns_of_it(self, base: Path) -> None:
        assert (
            f"「{STATED}」にすると、まだ調べていないこと「{gym.SEASON}」に"
            "抵触する可能性があります。"
        ) in _after(_section(base), 1, "stated")

    def test_the_warning_stands_on_the_line_of_the_proposal_from_the_records(
        self, base: Path
    ) -> None:
        line = _after(_section(base), 1, "stated")

        assert line.startswith("分析の記録から見ると、エージェントの案は")

    def test_items_that_cite_the_same_record_are_said_once(self, base: Path) -> None:
        line = _after(_section(base), 1, "stated")

        assert line.count("抵触する可能性") == 1
        assert gym.ASKED_SEASON not in line

    def test_an_expected_question_on_another_record_is_named_too(
        self, base: Path
    ) -> None:
        line = _after(_section(base), 2, "stated")

        assert f"まだ調べていないこと「{gym.MANAGER}」に抵触する可能性" in line
        assert (
            f"「{STATED}」にすると、顧客や読者に聞かれたら答えに困りそうなこと"
            f"「{gym.ASKED_LEAVING}」に抵触する可能性があります。"
        ) in line

    def test_the_reason_is_not_said_again_beside_a_warning(self, base: Path) -> None:
        assert "理由:" not in _after(_section(base), 1, "stated")

    @pytest.mark.parametrize("choice", ["suggested", "undetermined"])
    def test_no_other_choice_warns_and_the_reason_is_said(
        self, base: Path, choice: str
    ) -> None:
        line = _after(_section(base), 1, choice)

        assert "抵触" not in line
        assert "理由: 季節による偏りを、まだ数えていない。" in line

    def test_a_sentence_no_item_bears_on_gives_its_reason_when_stated(
        self, tmp_path: Path
    ) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        payload = gym.proposal()
        payload["not_yet"] = [n for n in payload["not_yet"] if n["bears_on"] != [1]]
        payload["expected_questions"] = [
            q for q in payload["expected_questions"] if q["bears_on"] != 1
        ]
        assert proposal_io.propose(gym.THEME, base_dir=insight, **payload)["written"]

        line = _after(_section(insight), 1, "stated")

        assert "抵触" not in line and "理由:" in line

    def test_the_warning_stops_no_choice(self, base: Path) -> None:
        stated = _with(_sentence(_section(base), 1), "data-choice", "stated")

        assert "disabled" not in stated[0].attrs


class TestWhatCannotBeSaidYet:
    """US-6 AC 3."""

    def test_each_item_says_which_sentence_it_bears_on_and_how_to_find_out(
        self, base: Path
    ) -> None:
        block = by_id(_section(base), "strength-not-yet")
        items = [squash(e.text()) for e in block.walk() if e.tag == "li"]

        assert block.children[0].text() == NOT_YET_HEAD
        assert items == [
            f"{gym.SEASON}（上の 1 の文に関わる）"
            "何を調べれば言えるようになるか: 入会の多い季節と少ない季節に分けて数える",
            f"{gym.MANAGER}（上の 2 の文に関わる）"
            "何を調べれば言えるようになるか: 同じ店の中で、声をかけた会員とかけない会員を比べる",
        ]


class TestHowTheAnswerToTheSubjectIsSpoken:
    """US-6 AC 5."""

    def test_it_comes_before_the_expected_questions(self, base: Path) -> None:
        ids = [e.attrs.get("id") for e in _section(base).children]

        assert ids.index("strength-spoken-answer") < ids.index("strength-questions")

    def test_it_says_that_nothing_new_is_added(self, base: Path) -> None:
        block = by_id(_section(base), "strength-spoken-answer")
        head, lead, *_ = block.children

        assert head.text() == SPOKEN_ANSWER_HEAD
        assert lead.text() == (
            f"{SUBJECT}「{gym.SUBJECT}」について、これまでの結果を合わせると、"
            "次のように話せます。上で選ぶと、今回の文の言い方がここに入ります。"
            "新しいことは足していません。"
        )

    def test_the_parts_follow_the_order_of_the_answer(self, base: Path) -> None:
        block = by_id(_section(base), "strength-spoken-answer")
        shown = [
            squash(e.text())
            for e in block.children[2].children
            if "hidden" not in e.attrs
        ]

        # Sentence 1 rewrites the first statement, the kept one follows, and
        # the sentences that add a statement come last.
        assert shown == [
            "（上の 1 の文をどこまで言い切るか選ぶと、ここに入ります）",
            gym.KEPT_SPOKEN,
            "（上の 2 の文をどこまで言い切るか選ぶと、ここに入ります）",
            "（上の 3 の文をどこまで言い切るか選ぶと、ここに入ります）",
        ]

    def test_the_spoken_line_of_each_choice_waits_hidden_in_its_place(
        self, base: Path
    ) -> None:
        block = by_id(_section(base), "strength-spoken-answer")
        waiting = {
            (e.attrs["data-for"], e.attrs["data-when"]): e
            for e in _with(block, "data-for")
        }

        assert set(waiting) == {
            ("1", "stated"), ("1", "suggested"), ("1", "undetermined"),
            ("2", "stated"), ("2", "suggested"), ("2", "undetermined"),
            ("3", "suggested"), ("3", "undetermined"),
        }  # fmt: skip
        assert all("hidden" in e.attrs for e in waiting.values())
        assert (
            waiting["3", "suggested"].text()
            == "料金プランによる退会の差は、小さそうです。"
        )

    def test_a_statement_a_sentence_would_rewrite_waits_as_it_was_written(
        self, base: Path
    ) -> None:
        block = by_id(_section(base), "strength-spoken-answer")
        kept = {e.attrs["data-aside-for"]: e for e in _with(block, "data-aside-for")}

        # Only sentence 1 rewrites a statement: set aside, the answer keeps it.
        assert set(kept) == {"1"}
        assert kept["1"].text() == gym.EARLY
        assert "hidden" in kept["1"].attrs

    def test_the_view_of_the_analyst_is_spoken_as_it_was_written(
        self, tmp_path: Path
    ) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        view = "退会は入会直後の数か月で決まると見る"
        tree = tree_io.load_tree_model(gym.THEME, insight)
        kept = [s.model_dump(mode="json") for s in tree.root().answers[-1].statements]
        tree_io.answer(
            gym.THEME,
            answers=[
                {
                    "node_id": gym.ROOT,
                    "statements": [
                        *kept,
                        {
                            "kind": "claim",
                            "text": view,
                            "cites": ["GYM-H01-E01"],
                            "analyst_view": True,
                        },
                    ],
                }
            ],
            base_dir=insight,
        )
        assert proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal())[
            "written"
        ]

        block = by_id(_section(insight), "strength-spoken-answer")

        assert view in [squash(e.text()) for e in block.children[2].children]


class TestTheExpectedQuestions:
    """US-6 AC 1, AC 3."""

    def test_each_question_holds_the_answer_of_every_choice_of_its_sentence(
        self, base: Path
    ) -> None:
        block = by_id(_section(base), "strength-questions")
        questions = [e for e in block.walk() if e.tag == "details"]

        assert block.children[0].text() == QUESTIONS_HEAD
        assert [q.children[0].text() for q in questions] == [
            gym.ASKED_SEASON,
            gym.ASKED_LEAVING,
            gym.ASKED_PRICE,
        ]
        answers = {
            e.attrs["data-when"]: e for e in _with(questions[0], "data-for", "1")
        }
        assert set(answers) == {"stated", "suggested", "undetermined"}
        assert all("hidden" in e.attrs for e in answers.values())
        assert answers["suggested"].text() == (
            "その可能性は残ります。季節による偏りは、まだ数えていません。"
        )

    def test_before_a_choice_it_says_where_the_answer_will_come(
        self, base: Path
    ) -> None:
        block = by_id(_section(base), "strength-questions")
        (waiting,) = _with(block, "data-unpicked", "2")

        assert "hidden" not in waiting.attrs
        assert waiting.text() == (
            "上の 2 の文をどこまで言い切るか選ぶと、ここに答えの案が出ます。"
        )

    def test_a_question_on_a_result_set_aside_gives_no_answer(self, base: Path) -> None:
        block = by_id(_section(base), "strength-questions")
        (aside,) = _with(block, "data-aside-for", "2")

        assert "hidden" in aside.attrs
        assert aside.text() == QUESTION_SET_ASIDE

    def test_a_proposal_without_one_has_no_block_for_them(self, tmp_path: Path) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        payload = gym.proposal() | {"expected_questions": [], "not_yet": []}
        assert proposal_io.propose(gym.THEME, base_dir=insight, **payload)["written"]

        ids = [e.attrs.get("id") for e in _section(insight).children]

        assert "strength-questions" not in ids and "strength-not-yet" not in ids
        assert "strength-spoken-answer" in ids


class TestAResultAgainstTheHypothesis:
    """ADR-0076 4: a statement that cites one outside 注意すべきこと says so."""

    def test_a_claim_of_the_subject_says_it_bears_the_answer_out(
        self, base: Path
    ) -> None:
        assert AGAINST_SUBJECT in _written(_section(base), 3, "suggested").text()

    def test_a_statement_that_leaves_it_open_does_not_say_so(self, base: Path) -> None:
        text = _written(_section(base), 3, "undetermined").text()

        assert AGAINST_OPEN in text and "支える" not in text

    def test_a_claim_of_an_answer_below_names_that_answer(self, base: Path) -> None:
        (below,) = _with(_sentence(_section(base), 3), "data-below", "GYM-Q04")

        assert f"{gym.SMALL_GAP}{AGAINST_BELOW}" in squash(below.text())

    def test_a_statement_on_no_such_result_says_nothing(self, base: Path) -> None:
        section = _section(base)

        assert "逆らう" not in _sentence(section, 1).text()
        assert "逆らう" not in _sentence(section, 2).text()

    def test_a_caution_that_cites_it_says_nothing(self, tmp_path: Path) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        payload = gym.proposal()
        payload["answers"][2]["statements"][0]["kind"] = "weakening"
        assert proposal_io.propose(gym.THEME, base_dir=insight, **payload)["written"]

        (below,) = _with(_sentence(_section(insight), 3), "data-below", "GYM-Q04")

        assert "逆らう" not in below.text()

    def test_stating_it_says_so_as_well(self, judged: Path) -> None:
        assert AGAINST_SUBJECT in _written(_section(judged), 3, "stated").text()


class TestARoundThatChangesOnlyTheAnswersBelow:
    def test_it_lays_out_nothing_spoken(self, tmp_path: Path) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        payload = gym.proposal_below_only()
        assert proposal_io.propose(gym.THEME, base_dir=insight, **payload)["written"]

        section = _section(insight)
        ids = [e.attrs.get("id") for e in section.children]

        assert not {"strength-spoken-answer", "strength-questions", "strength-not-yet"}.intersection(ids)  # fmt: skip
        assert SPOKEN_HEAD not in section.text()


class TestTheNoteStandsOnWhatIsWritten:
    """ADR-0076 4: on a statement the round writes, never on one that goes."""

    def test_a_statement_the_answer_below_no_longer_holds_takes_no_note(
        self, tmp_path: Path
    ) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        before = "料金プランは退会に効かない"
        tree_io.answer(
            gym.THEME,
            answers=[
                {
                    "node_id": "GYM-Q04",
                    "statements": [
                        {"kind": "claim", "text": before, "cites": ["GYM-H03-E01"]}
                    ],
                }
            ],
            base_dir=insight,
        )
        assert proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal())[
            "written"
        ]

        (below,) = _with(_sentence(_section(insight), 3), "data-below", "GYM-Q04")
        items = [squash(e.text()) for e in below.walk() if e.tag == "li"]

        assert [("逆らう" in item) for item in items] == [False, True]
        assert before in items[0] and gym.SMALL_GAP in items[1]
