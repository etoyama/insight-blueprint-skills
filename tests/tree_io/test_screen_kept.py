"""Tests of the strength screen for the statements of before (Epic 38, Story 38.8, US-7).

The statements the round does not change are folded with their count, and
each can be taken out of the answer (AC 1, AC 2). A statement raised for
another look says why it is offered, and is left as it is unless the analyst
chooses (AC 3, AC 4). The page and the chat say all of it from one screen.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from skills._shared import design_io, proposal_io, tree_io
from skills._shared.strength_read import strength_screen_of
from skills._shared.strength_screen import StrengthScreen
from skills._shared.strength_words import (
    KEPT_MARK,
    KEPT_NOTE,
    NEED_ONE,
    NEED_STRENGTH,
    RAISED_KEPT,
    REMOVE,
    REPLY_REMOVED,
    kept_summary,
    raised_line,
    removed_line,
    shown_before_line,
    statement_line,
)
from tests import _strength_tree as gym
from tests._tree_page import by_id, parse, squash

CHOICES = {"1": "suggested", "2": "stated", "3": "undetermined"}


@pytest.fixture
def base(tmp_path: Path) -> Path:
    insight = tmp_path / ".insight"
    gym.build_with_proposal(insight)
    return insight


@pytest.fixture
def raised(tmp_path: Path) -> Path:
    insight = tmp_path / ".insight"
    gym.build_with_raised(insight)
    return insight


def _screen(base: Path) -> StrengthScreen:
    screen = strength_screen_of(gym.THEME, base)
    assert screen is not None
    return screen


def _section(base: Path):
    html = Path(tree_io.render(gym.THEME, base_dir=base)["path"]).read_text("utf-8")
    return by_id(parse(html), "strength")


def _all(node, tag: str) -> list:
    return [found for found in node.walk() if found.tag == tag]


def _page(base: Path) -> str:
    return squash(_section(base).text())


def _chat(base: Path, reply: dict | None = None) -> dict:
    return tree_io.chat(gym.THEME, reply=reply, base_dir=base)


def _reply(**over: object) -> dict:
    return {"round": 2, "choices": CHOICES} | over


class TestTheStatementsTheRoundDoesNotChange:
    def test_the_screen_holds_them_in_the_order_of_the_answer(self, base: Path) -> None:
        assert [s.text for s in _screen(base).kept] == [gym.KEPT]

    def test_a_statement_a_sentence_rewrites_is_not_one_of_them(
        self, raised: Path
    ) -> None:
        assert [s.text for s in _screen(raised).kept] == [gym.KEPT]

    def test_the_fold_says_how_many_there_are(self, base: Path) -> None:
        screen = _screen(base)

        assert kept_summary(screen) == "いまの答えのうち、今回は変えない文 1つ"

    def test_the_page_and_the_chat_say_the_count_and_each_statement(
        self, base: Path
    ) -> None:
        screen = _screen(base)
        said = [kept_summary(screen), KEPT_NOTE, gym.KEPT]

        assert [s for s in said if squash(s) not in _page(base)] == []
        assert [s for s in said if squash(s) not in squash(_chat(base)["text"])] == []

    def test_the_page_folds_them_and_offers_to_take_each_out(self, base: Path) -> None:
        fold = by_id(_section(base), "strength-kept")

        assert fold.tag == "details" and "open" not in fold.attrs
        assert KEPT_MARK in fold.text() and REMOVE in fold.text()
        (box,) = _all(fold, "input")
        assert box.attrs["type"] == "checkbox"
        assert box.attrs["data-remove"] == removed_line(gym.KEPT)

    def test_no_box_is_ticked_before_the_analyst_ticks_it(self, base: Path) -> None:
        (box,) = _all(by_id(_section(base), "strength-kept"), "input")

        assert "checked" not in box.attrs

    def test_the_chat_says_how_to_take_one_out_in_the_reply(self, base: Path) -> None:
        text = _chat(base)["text"]

        assert REPLY_REMOVED in text
        assert removed_line(gym.KEPT) in text
        # The page's word for a box is not the chat's.
        assert KEPT_MARK not in text

    def test_a_round_of_answers_below_folds_them_too(self, tmp_path: Path) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal_below_only())

        assert [s.text for s in _screen(insight).kept] == [gym.EARLY, gym.KEPT]
        assert kept_summary(_screen(insight)) in _page(insight)

    def test_a_subject_with_no_answer_yet_has_no_fold(self, tmp_path: Path) -> None:
        screen = _screen_without_kept(tmp_path)

        assert screen.kept == ()


def _screen_without_kept(tmp_path: Path) -> StrengthScreen:
    insight = tmp_path / ".insight"
    gym.build(insight, verdict_of_h03="rejected", raised=True)
    payload = gym.proposal_raised()
    payload["sentences"].append(
        payload["sentences"][3]
        | {"replaces": gym.KEPT, "raised_for": {"kind": "says_more", "why": "同じ"}}
    )
    del payload["spoken_kept"]
    written = proposal_io.propose(gym.THEME, base_dir=insight, **payload)
    assert written["written"], written
    return _screen(insight)


class TestResultsShownInAnEarlierRound:
    def test_only_their_count_is_said(self, tmp_path: Path) -> None:
        # Round 2 left GYM-H04-E01 out of the subject; round 3 shows it again.
        insight = tmp_path / ".insight"
        gym.build_with_proposal(insight)
        proposal_io.confirm(gym.THEME, round=2, choices=CHOICES, base_dir=insight)
        design_io.append_journal_event(
            "GYM-H04",
            {"type": "evidence", "content": "休会の後に戻る会員がいた"},
            insight,
        )
        written = proposal_io.propose(
            gym.THEME,
            base_dir=insight,
            sentences=[],
            answers=[
                {
                    "node_id": "GYM-Q05",
                    "statements": [
                        {"kind": "claim", "text": gym.PAUSE, "cites": ["GYM-H04-E01"]},
                        {
                            "kind": "claim",
                            "text": "休会の後に戻る会員がいた",
                            "cites": ["GYM-H04-E02"],
                        },
                    ],
                }
            ],
            left_out={"GYM-H04-E02": "主題の文でまだ扱っていない"},
        )
        assert written["written"], written
        screen = _screen(insight)

        # GYM-H01-E05 and GYM-H04-E01 were shown in round 2.
        assert screen.shown_before == 2
        line = shown_before_line(screen)
        assert line == (
            "前の回までの振り返りで確かめたうえで、"
            "主題の答えのもとにしなかった分析結果が 2 件あります。"
        )
        assert line in _page(insight)
        assert line in _chat(insight)["text"]

    def test_with_none_nothing_is_said(self, base: Path) -> None:
        assert _screen(base).shown_before == 0
        assert "前の回までの振り返り" not in _page(base)
        assert "前の回までの振り返り" not in _chat(base)["text"]


class TestASentenceRaisedForAnotherLook:
    def test_one_whose_question_is_analysed_names_the_question(
        self, raised: Path
    ) -> None:
        sentence = _screen(raised).sentences[2]

        assert sentence.raised == (
            "いまの答えのこの文が「まだ決められない」とした点は、"
            "論点 GYM-Q04「料金プランは退会に効くか」で調べ終えました。"
        )

    def test_one_that_seems_to_say_more_gives_the_reason_of_the_proposal(
        self, raised: Path
    ) -> None:
        sentence = _screen(raised).sentences[3]

        assert sentence.raised == (
            "いまの答えのこの文は、もとになった分析の記録より強く言っているように見えます。"
            f"理由: {gym.OVERSAID_WHY}。"
        )

    def test_a_sentence_for_a_new_result_is_not_raised(self, raised: Path) -> None:
        assert _screen(raised).sentences[0].raised is None

    def test_the_page_and_the_chat_say_why_and_that_it_may_be_left(
        self, raised: Path
    ) -> None:
        said = [raised_line(s) for s in _screen(raised).sentences[2:]]

        assert all(line.endswith(RAISED_KEPT) for line in said)
        assert [s for s in said if squash(s) not in _page(raised)] == []
        assert [s for s in said if squash(s) not in squash(_chat(raised)["text"])] == []

    def test_the_page_marks_the_sentences_that_need_no_choice(
        self, raised: Path
    ) -> None:
        items = [
            node
            for node in _all(_section(raised), "div")
            if "data-sentence" in node.attrs
        ]

        assert ["data-optional" in item.attrs for item in items] == [
            False,
            False,
            True,
            True,
        ]

    def test_left_unchosen_in_the_chat_it_is_not_missing_and_stays(
        self, raised: Path
    ) -> None:
        said = _chat(raised, {"round": 2, "choices": {"1": "suggested", "2": "stated"}})

        assert NEED_STRENGTH not in said["text"]
        assert said["confirm"]["choices"] == {"1": "suggested", "2": "stated"}
        assert RAISED_KEPT in said["text"]
        # Spoken as it was written: the answer keeps the statement.
        assert gym.OVERSAID in said["text"].split(RAISED_KEPT)[-1]

    def test_what_the_chat_gives_confirms(self, raised: Path) -> None:
        said = _chat(raised, {"round": 2, "choices": {"1": "suggested", "2": "stated"}})

        done = proposal_io.confirm(gym.THEME, base_dir=raised, **said["confirm"])

        assert done["round"] == 2


class TestTakingAStatementOutInTheChat:
    def test_the_reply_names_it_by_its_text_and_the_confirmation_takes_it(
        self, base: Path
    ) -> None:
        said = _chat(base, _reply(removed=[gym.KEPT]))

        assert said["confirm"]["removed"] == [gym.KEPT]
        assert removed_line(gym.KEPT) in said["text"]
        proposal_io.confirm(gym.THEME, base_dir=base, **said["confirm"])
        root = tree_io.load_tree_model(gym.THEME, base).root().current_answer()
        assert root is not None
        assert gym.KEPT not in [s.text for s in root.statements]

    def test_without_one_the_confirmation_is_given_no_removed(self, base: Path) -> None:
        assert "removed" not in _chat(base, _reply())["confirm"]

    def test_the_spoken_answer_leaves_its_line_out(self, base: Path) -> None:
        kept = _chat(base, _reply())["text"]
        gone = _chat(base, _reply(removed=[gym.KEPT]))["text"]

        assert gym.KEPT_SPOKEN in kept
        assert gym.KEPT_SPOKEN not in gone

    def test_a_text_that_is_not_one_of_the_fold_is_refused(self, base: Path) -> None:
        with pytest.raises(ValueError, match="removed"):
            _chat(base, _reply(removed=[gym.EARLY]))

    def test_removing_every_statement_is_said_as_missing(self, tmp_path: Path) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal_below_only())

        said = _chat(
            insight, {"round": 2, "choices": {}, "removed": [gym.EARLY, gym.KEPT]}
        )

        assert NEED_ONE in said["text"]
        assert said["confirm"] is None

    def test_a_view_written_with_it_leaves_a_statement(self, tmp_path: Path) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal_below_only())
        view = {
            "kind": "claim",
            "text": "休会の制度は試す価値があると見ている",
            "cites": ["GYM-H04-E01"],
            "analyst_view": True,
        }

        said = _chat(
            insight,
            {"round": 2, "choices": {}, "removed": [gym.EARLY, gym.KEPT], "view": view},
        )

        assert NEED_ONE not in said["text"]
        assert said["confirm"]["removed"] == [gym.EARLY, gym.KEPT]


class TestThePageGathersWhatIsTakenOut:
    def test_the_script_reads_the_line_and_the_missing_word_from_the_page(
        self, base: Path
    ) -> None:
        section = _section(base)
        gathered = by_id(section, "strength-gathered")

        assert gathered.attrs["data-need-one"] == NEED_ONE
        # Each kept line of the spoken answer is tied to its box.
        (box,) = _all(by_id(section, "strength-kept"), "input")
        spoken = by_id(section, "strength-spoken-answer")
        tied = [p for p in _all(spoken, "p") if "data-kept-line" in p.attrs]
        assert [p.attrs["data-kept-line"] for p in tied] == [box.attrs["data-kept"]]
        assert (
            statement_line(_screen(base).kept[0])
            in by_id(section, "strength-kept").text()
        )
