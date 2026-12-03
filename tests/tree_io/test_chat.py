"""Tests of ``tree_io chat`` (Epic 38 US-5): the strength screen said in the chat.

The chat and the page say the same sentences, both made from one
``StrengthScreen`` (ADR-0072). The proposal from the records comes only in the
output that follows the analyst's choices, a figure is sent only when its
number is asked for, and the reply is the one ``tree_io confirm`` reads.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from insight_blueprint.models.proposal import StrengthChoice
from skills._shared import design_io, proposal_io, tree_io
from skills._shared.strength_read import strength_screen_of
from skills._shared.strength_screen import StrengthScreen
from skills._shared.strength_words import (
    ASK_STRENGTH,
    BELOW_CHANGE_WORDS,
    BELOW_NOTE,
    CHOICES_MEAN,
    LAID_OUT,
    NEED_STRENGTH,
    NEED_WHY,
    NOT_YET_HEAD,
    ONCE_CHOSEN,
    QUESTION_SET_ASIDE,
    QUESTIONS_HEAD,
    REVIEW_WHAT,
    REVIEW_WHY,
    SET_ASIDE_WHY,
    SPOKEN_ANSWER_FILLS,
    SPOKEN_ANSWER_HEAD,
    SPOKEN_HEAD,
    TO_WRITE_BELOW_ONLY,
    VIEW_LABEL,
    VIEW_NOTE,
    WRITTEN_HEAD,
    against_note,
    below_only_line,
    below_only_summary,
    below_summary,
    capped_line,
    change_line,
    figure_line,
    gathered_head,
    heading,
    how_to_find_out_line,
    lead,
    left_out_line,
    not_yet_line,
    other_metrics_line,
    proposed_line,
    question_unpicked,
    records_summary,
    result_line,
    set_aside_note,
    source_line,
    spoken_answer_lead,
    spoken_unpicked,
    statement_line,
    verdict_line,
)
from skills._shared.tree_words import CHOICE_WORDS
from tests import _strength_tree as gym
from tests._tree_page import by_id, parse, squash


@pytest.fixture
def base(tmp_path: Path) -> Path:
    insight = tmp_path / ".insight"
    gym.build_with_proposal(insight)
    return insight


def _screen(base: Path) -> StrengthScreen:
    screen = strength_screen_of(gym.THEME, base)
    assert screen is not None
    return screen


def _chat(base: Path, reply: dict | None = None) -> dict:
    return tree_io.chat(gym.THEME, reply=reply, base_dir=base)


def _page_text(base: Path) -> str:
    html = Path(tree_io.render(gym.THEME, base_dir=base)["path"]).read_text("utf-8")
    return squash(by_id(parse(html), "strength").text())


def _said_on_both(screen: StrengthScreen) -> list[str]:
    """Every sentence the page lays out before a choice, from the shared functions."""
    said = [heading(screen), lead(screen)]
    if screen.sentences:
        said += [LAID_OUT, CHOICES_MEAN, ONCE_CHOSEN]
    for sentence in screen.sentences:
        said += [
            source_line(sentence),
            f"{sentence.number}. {sentence.text}",
            change_line(sentence),
            ASK_STRENGTH,
        ]
        for analysis in sentence.analyses:
            said.append(records_summary(analysis))
            said += analysis.records
            said += [result_line(analysis, r) for r in analysis.results]
            if analysis.other_metrics:
                said.append(other_metrics_line(analysis))
            said += [figure_line(f) for f in analysis.figures]
            if analysis.verdict_shown:
                said.append(verdict_line(analysis))
            if analysis.review_advised:
                said += [REVIEW_WHY, REVIEW_WHAT]
        said += [capped_line(a) for a in sentence.capped_by()]
        for source in sentence.sources:
            if source.changes:
                said += [below_summary(source), BELOW_NOTE]
            for change in source.changes:
                said.append(statement_line(change.statement))
                said.append(f"（{BELOW_CHANGE_WORDS[change.change]}）")
                said += [left_out_line(why) for why in change.left_out]
    if screen.below_only:
        said.append(below_only_summary(screen))
    for below in screen.below_only:
        said.append(below_only_line(below))
        said += [statement_line(c.statement) for c in below.changes]
    if screen.not_yet:
        said.append(NOT_YET_HEAD)
    for item in screen.not_yet:
        said += [not_yet_line(item), how_to_find_out_line(item)]
    said += [VIEW_LABEL, VIEW_NOTE]
    return said


class TestTheChatSaysWhatThePageSays:
    """US-5 AC 1."""

    def test_every_sentence_of_the_page_is_said_in_the_chat(self, base: Path) -> None:
        said = _said_on_both(_screen(base))
        page = _page_text(base)
        chat = squash(_chat(base)["text"])

        assert [s for s in said if squash(s) not in page] == []
        assert [s for s in said if squash(s) not in chat] == []

    def test_a_sentence_offers_only_the_choices_the_page_lets_be_pressed(
        self, base: Path
    ) -> None:
        text = _chat(base)["text"]
        stated, suggested, undetermined = (CHOICE_WORDS[c] for c in StrengthChoice)

        assert f"1 の文: {stated} | {suggested} | {undetermined}" in text
        assert f"3 の文: {suggested} | {undetermined}" in text

    def test_the_chat_says_no_word_only_a_page_can_mean(self, base: Path) -> None:
        text = _chat(base)["text"]

        assert "下の分析ノート" not in text
        assert "押" not in text
        assert "貼" not in text

    def test_a_round_that_changes_no_sentence_of_the_subject_offers_no_choice(
        self, tmp_path: Path
    ) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal_below_only())
        screen = strength_screen_of(gym.THEME, insight)
        assert screen is not None
        text = _chat(insight)["text"]
        chat = squash(text)

        assert [s for s in _said_on_both(screen) if squash(s) not in chat] == []
        assert " の文: " not in text

    def test_without_a_proposal_of_this_round_the_command_refuses(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        monkeypatch.setattr("sys.stdin", io.StringIO(""))

        code = tree_io._main(["chat", "--theme", gym.THEME, "--base-dir", str(insight)])

        assert code == 1


class TestTheProposalComesAfterTheChoice:
    """US-5 AC 2."""

    def test_the_first_output_holds_no_proposal_from_the_records(
        self, base: Path
    ) -> None:
        text = _chat(base)["text"]

        for shown in _screen(base).sentences:
            for choice in shown.variants:
                assert proposed_line(shown, choice) not in text
        for sentence in gym.proposal()["sentences"]:
            assert sentence["reason"] not in text

    def test_after_the_choices_each_chosen_sentence_says_the_proposal_and_what_it_writes(
        self, base: Path
    ) -> None:
        screen = _screen(base)
        first = screen.sentences[0]
        text = _chat(
            base,
            {
                "round": 2,
                "choices": {"1": "stated", "2": "suggested", "3": "undetermined"},
            },
        )["text"]

        assert proposed_line(first, StrengthChoice.stated) in text
        assert WRITTEN_HEAD in text
        for statement in first.variants[StrengthChoice.stated]:
            assert statement_line(statement) in text
        assert statement_line(first.variants[StrengthChoice.suggested][0]) not in text

    def test_a_sentence_not_chosen_is_said_with_the_words_of_the_page(
        self, base: Path
    ) -> None:
        text = _chat(base, {"round": 2, "choices": {"1": "stated"}})["text"]

        assert f"2 {NEED_STRENGTH}、3 {NEED_STRENGTH}" in text
        assert "理由: 声をかけた店は限られ" not in text

    def test_a_result_set_aside_leaves_its_sentence_unwritten(self, base: Path) -> None:
        screen = _screen(base)
        text = _chat(
            base,
            {
                "round": 2,
                "choices": {"1": "stated", "3": "suggested"},
                "set_aside": {"GYM-H02": "声をかけた店が少ない"},
            },
        )["text"]

        assert set_aside_note(screen.sentences[1]) in text
        assert NEED_STRENGTH not in text

    def test_a_result_set_aside_without_a_reason_is_said_with_the_words_of_the_page(
        self, base: Path
    ) -> None:
        text = _chat(
            base,
            {
                "round": 2,
                "choices": {"1": "stated", "3": "suggested"},
                "set_aside": {"GYM-H02": " "},
            },
        )["text"]

        assert f"GYM-H02 {NEED_WHY}" in text

    def test_a_reply_to_another_round_is_refused(self, base: Path) -> None:
        with pytest.raises(ValueError, match="round 3"):
            _chat(base, {"round": 3, "choices": {"1": "stated"}})


_ALL = {"round": 2, "choices": {"1": "stated", "2": "suggested", "3": "undetermined"}}


def _lines(base: Path, reply: dict) -> list[str]:
    return [line.strip() for line in _chat(base, reply)["text"].splitlines()]


class TestWhatIsSaidToTheCustomer:
    """US-6: the chat says what the page says, from the same screen."""

    def test_how_a_chosen_sentence_is_spoken_follows_what_it_writes(
        self, base: Path
    ) -> None:
        first = _screen(base).sentences[0]
        lines = _lines(base, _ALL)
        written = lines.index(statement_line(first.variants[StrengthChoice.stated][0]))

        assert lines[written + 1 : written + 3] == [
            SPOKEN_HEAD,
            first.spoken[StrengthChoice.stated],
        ]

    def test_no_spoken_line_is_said_before_the_choice(self, base: Path) -> None:
        text = _chat(base)["text"]

        for sentence in _screen(base).sentences:
            for spoken in sentence.spoken.values():
                assert spoken not in text

    def test_stating_a_sentence_an_item_bears_on_warns_as_the_page_does(
        self, base: Path
    ) -> None:
        screen = _screen(base)
        lines = _lines(base, _ALL)

        assert proposed_line(screen.sentences[0], StrengthChoice.stated) in lines
        assert sum("抵触する可能性" in line for line in lines) == 1
        assert squash(
            proposed_line(screen.sentences[0], StrengthChoice.stated)
        ) in _page_text(base)

    def test_the_answer_to_the_subject_is_spoken_in_the_order_of_the_answer(
        self, base: Path
    ) -> None:
        screen = _screen(base)
        lines = _lines(base, _ALL)
        head = lines.index(SPOKEN_ANSWER_HEAD)

        assert lines[head + 1 : head + 6] == [
            spoken_answer_lead(screen.subject, on_page=False),
            screen.sentences[0].spoken[StrengthChoice.stated],
            gym.KEPT_SPOKEN,
            screen.sentences[1].spoken[StrengthChoice.suggested],
            screen.sentences[2].spoken[StrengthChoice.undetermined],
        ]
        assert SPOKEN_ANSWER_FILLS not in " ".join(lines)

    def test_a_sentence_not_chosen_yet_only_marks_its_place(self, base: Path) -> None:
        lines = _lines(base, {"round": 2, "choices": {"1": "stated"}})
        head = lines.index(SPOKEN_ANSWER_HEAD)

        assert lines[head + 4 : head + 6] == [spoken_unpicked(2), spoken_unpicked(3)]

    def test_a_sentence_not_written_this_round_has_no_place(self, base: Path) -> None:
        reply = {
            "round": 2,
            "choices": {"1": "stated", "3": "suggested"},
            "set_aside": {"GYM-H02": "声をかけた店が少ない"},
        }
        screen = _screen(base)
        lines = _lines(base, reply)
        head = lines.index(SPOKEN_ANSWER_HEAD)

        assert lines[head + 2 : head + 5] == [
            screen.sentences[0].spoken[StrengthChoice.stated],
            gym.KEPT_SPOKEN,
            screen.sentences[2].spoken[StrengthChoice.suggested],
        ]

    def test_a_statement_that_stays_unrewritten_is_spoken_as_it_was_written(
        self, base: Path
    ) -> None:
        reply = {
            "round": 2,
            "choices": {"2": "stated", "3": "suggested"},
            "set_aside": {"GYM-H01": "季節を見ていない"},
        }
        lines = _lines(base, reply)
        head = lines.index(SPOKEN_ANSWER_HEAD)

        # Sentence 1 would rewrite it; set aside, the answer keeps it as it was.
        assert lines[head + 2 : head + 4] == [gym.EARLY, gym.KEPT_SPOKEN]

    def test_the_expected_questions_follow_with_the_answer_of_the_choice(
        self, base: Path
    ) -> None:
        screen = _screen(base)
        lines = _lines(base, _ALL)
        head = lines.index(QUESTIONS_HEAD)

        assert head > lines.index(SPOKEN_ANSWER_HEAD)
        assert lines[head + 1 : head + 7] == [
            gym.ASKED_SEASON,
            screen.questions[0].answers[StrengthChoice.stated],
            gym.ASKED_LEAVING,
            screen.questions[1].answers[StrengthChoice.suggested],
            gym.ASKED_PRICE,
            screen.questions[2].answers[StrengthChoice.undetermined],
        ]

    def test_a_question_waits_for_its_choice_or_says_its_result_is_set_aside(
        self, base: Path
    ) -> None:
        screen = _screen(base)
        lines = _lines(
            base,
            {
                "round": 2,
                "choices": {"1": "stated"},
                "set_aside": {"GYM-H02": "声をかけた店が少ない"},
            },
        )
        head = lines.index(QUESTIONS_HEAD)

        assert lines[head + 3 : head + 7] == [
            gym.ASKED_LEAVING,
            QUESTION_SET_ASIDE,
            gym.ASKED_PRICE,
            question_unpicked(screen.questions[2]),
        ]

    def test_a_statement_on_a_result_against_its_hypothesis_says_so(
        self, base: Path
    ) -> None:
        screen = _screen(base)
        open_one = screen.sentences[2].variants[StrengthChoice.undetermined][0]
        note = against_note(screen.against, open_one, subject=True)

        assert note == "（分析設計の検証仮説には逆らう結果）"
        assert f"{statement_line(open_one)}{note}" in _lines(base, _ALL)
        below = "料金プランによる退会の差は小さかった（分析設計の検証仮説には逆らう結果。この論点の答えは支える）"
        assert below in _chat(base)["text"]

    def test_a_round_of_answers_below_says_nothing_spoken(self, tmp_path: Path) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal_below_only())

        before = _chat(insight)["text"]
        after = _chat(insight, {"round": 2})["text"]

        for said in (SPOKEN_HEAD, SPOKEN_ANSWER_HEAD, QUESTIONS_HEAD, NOT_YET_HEAD):
            assert said not in before and said not in after


class TestAFigureIsSentOnlyWhenItsNumberIsAsked:
    """US-5 AC 3."""

    def test_each_figure_has_its_file_and_the_line_said_before_sending_it(
        self, base: Path
    ) -> None:
        (figure,) = _chat(base)["figures"]
        path = Path(figure["path"])

        assert (figure["design_id"], figure["number"]) == ("GYM-H01", 1)
        assert path.is_file()
        assert path == base.resolve() / "notebooks" / "GYM-H01_fig01.png"
        assert str(path) in figure["before_sending"]
        assert "この会話" in figure["before_sending"]
        assert "見えます" in figure["before_sending"]

    def test_the_chat_says_how_to_ask_for_one_figure_by_its_number(
        self, base: Path
    ) -> None:
        text = _chat(base)["text"]

        assert "分析 GYM-H01 の図 1" in text
        assert "1枚" in text

    def test_no_figure_and_no_way_to_ask_for_one_when_there_is_none(
        self, base: Path
    ) -> None:
        for figure in (base / "notebooks").glob("*_verdict.json"):
            figure.write_text(json.dumps({"metrics": {}}), encoding="utf-8")
        said = _chat(base)

        assert said["figures"] == []
        assert "図の番号" not in said["text"]


class TestTheTextAloneIsEnoughToChoose:
    """US-5 AC 4."""

    def test_the_chat_ends_with_the_shape_of_the_reply(self, base: Path) -> None:
        screen = _screen(base)
        text = _chat(base)["text"]

        assert gathered_head(screen) in text
        assert f"GYM-H02 の結果は今回はまだ答えに使わない: {SET_ASIDE_WHY}" in text
        assert "GYM-H02 の結果は、答えを更新する前にレビューを受ける" in text
        assert text.index(gathered_head(screen)) > text.index(VIEW_NOTE)


class TestTheReplyIsReadAsThePageReplyIs:
    """US-5 AC 5."""

    def test_the_reply_said_in_the_chat_confirms_as_the_pasted_one_does(
        self, base: Path
    ) -> None:
        said = _chat(
            base,
            {
                "round": 2,
                "choices": {"1": "suggested", "3": "undetermined"},
                "set_aside": {"GYM-H02": "声をかけた\n店が少ない"},
            },
        )
        assert said["confirm"] == {
            "round": 2,
            "choices": {"1": "suggested", "3": "undetermined"},
            "set_aside": ["GYM-H02"],
        }
        assert said["not_used_yet"] == [
            {"id": "GYM-H02", "content": "声をかけた 店が少ない"}
        ]
        for mark in said["not_used_yet"]:
            design_io.not_used_yet(mark["id"], mark["content"], base_dir=base)

        written = proposal_io.confirm(gym.THEME, base_dir=base, **said["confirm"])

        assert written["written"], written

    def test_a_reply_that_lacks_a_choice_gives_nothing_to_confirm(
        self, base: Path
    ) -> None:
        said = _chat(base, {"round": 2, "choices": {"1": "stated"}})

        assert said["confirm"] is None
        assert said["not_used_yet"] is None

    def test_the_command_reads_the_reply_from_stdin(
        self,
        base: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        reply = {"round": 2, "choices": {"1": "stated"}}
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(reply)))

        code = tree_io._main(
            ["chat", "--theme", gym.THEME, "--with-reply", "--base-dir", str(base)]
        )

        assert code == 0
        assert (
            proposed_line(_screen(base).sentences[0], StrengthChoice.stated)
            in (json.loads(capsys.readouterr().out)["text"])
        )


class TestTheReplyIsCheckedAsThePageGathersIt:
    """The review of 38.6: the chat takes no reply the page could not gather."""

    def test_a_choice_for_a_sentence_set_aside_is_dropped_as_the_page_drops_it(
        self, base: Path
    ) -> None:
        said = _chat(
            base,
            {
                "round": 2,
                "choices": {"1": "stated", "2": "stated", "3": "suggested"},
                "set_aside": {"GYM-H02": "店が少ない"},
            },
        )

        assert said["confirm"]["choices"] == {"1": "stated", "3": "suggested"}
        assert proposal_io.confirm(
            gym.THEME, dry_run=True, base_dir=base, **said["confirm"]
        )

    @pytest.mark.parametrize(
        "reply",
        [
            {"choices": {"9": "stated"}},
            {"choices": {"0": "stated"}},
            {"choices": {"01": "stated"}},
            {"choices": ["stated"]},
            {"set_aside": {"NOPE-H99": "x"}},
            {"set_aside": {"GYM-H02": None}},
            {"set_aside": ["GYM-H02"]},
            {"review": ["GYM-H01"]},
            {"view": "見立て"},
        ],
    )
    def test_a_reply_the_page_could_not_gather_is_refused(
        self, base: Path, reply: dict
    ) -> None:
        with pytest.raises(ValueError):
            _chat(base, {"round": 2, **reply})

    def test_a_reply_that_asks_for_a_review_chooses_nothing(self, base: Path) -> None:
        said = _chat(
            base,
            {"round": 2, "choices": {"1": "stated"}, "review": ["GYM-H02"]},
        )

        assert said["review"] == ["GYM-H02"]
        assert said["confirm"] is None
        assert said["not_used_yet"] is None
        assert "GYM-H02 の結果は、答えを更新する前にレビューを受ける" in said["text"]
        assert NEED_STRENGTH not in said["text"]

    def test_the_view_of_the_reply_goes_into_what_the_confirmation_takes(
        self, base: Path
    ) -> None:
        view = {
            "kind": "claim",
            "text": "退会は入会直後の数か月で決まると見る",
            "cites": ["GYM-H01-E01"],
            "analyst_view": True,
        }
        said = _chat(
            base,
            {
                "round": 2,
                "choices": {"1": "stated", "2": "stated", "3": "suggested"},
                "view": view,
            },
        )

        assert said["confirm"]["view"] == view

    def test_a_round_of_answers_below_asks_whether_it_may_be_written(
        self, tmp_path: Path
    ) -> None:
        insight = tmp_path / ".insight"
        gym.build(insight)
        proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal_below_only())

        said = _chat(insight, {"round": 2})

        assert said["text"] == TO_WRITE_BELOW_ONLY
        assert said["confirm"] == {"round": 2, "choices": {}, "set_aside": []}

    def test_an_analysis_only_set_aside_says_no_result_the_page_does_not(
        self, base: Path
    ) -> None:
        text = _chat(base)["text"]

        assert text.count(REVIEW_WHY) == 1
