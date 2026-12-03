"""Tests for the strength screen on the tree page (Epic 38, Story 38.5, US-1).

``tree_io render`` lays out the proposal of the round as one section: each
sentence of the subject that changes, with the results it rests on, and the
three choices of how far it is said. The section reads the proposal file and
the records; its script only shows, hides and gathers what the page holds.
Synthetic data only (``tests._strength_tree``).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from skills._shared import design_io, proposal_io, tree_io
from skills._shared.strength_words import (
    ASK_STRENGTH,
    BELOW_NOTE,
    CHOICES_MEAN,
    GATHER_BUTTON,
    HEADING,
    HEADING_BELOW_ONLY,
    ONCE_PASTED,
    REVIEW_FIRST,
    REVIEW_NOTE,
    REVIEW_WHAT,
    REVIEW_WHY,
    SET_ASIDE,
    UNDO_NOTE,
)
from skills._shared.tree_proposal import proposal_path
from skills._shared.tree_words import SUBJECT, reflection
from tests import _strength_tree as gym
from tests._tree_page import Element, by_id, parse, squash

_LEFT_OUT_WHY = gym.proposal()["left_out"]["GYM-H01-E05"]


@pytest.fixture
def base(tmp_path: Path) -> Path:
    insight = tmp_path / ".insight"
    gym.build_with_proposal(insight)
    return insight


def _html(base: Path) -> str:
    return Path(tree_io.render(gym.THEME, base_dir=base)["path"]).read_text("utf-8")


def _section(base: Path) -> Element:
    return by_id(parse(_html(base)), "strength")


def _sentences(section: Element) -> list[Element]:
    return [e for e in section.walk() if "data-sentence" in e.attrs]


def _hidden(element: Element, section: Element) -> bool:
    node: Element | None = element
    while node is not None and node is not section:
        if "hidden" in node.attrs:
            return True
        node = node.parent
    return False


def _folded(element: Element) -> bool:
    node = element.parent
    while node is not None:
        if node.tag == "details":
            return True
        node = node.parent
    return False


def _shown_text(section: Element) -> str:
    """What reads on the section before anything is pressed or opened."""

    def text(element: Element) -> str:
        if "hidden" in element.attrs or element.tag in ("details", "textarea"):
            return ""
        return "".join(p if isinstance(p, str) else text(p) for p in element.parts)

    return squash(text(section))


def _buttons(element: Element, attr: str) -> list[Element]:
    return [e for e in element.walk() if e.tag == "button" and attr in e.attrs]


class TestWhatTheScreenAsks:
    def test_it_says_first_what_is_decided_here(self, base: Path) -> None:
        section = _section(base)
        heading, lead, *_ = section.children

        assert heading.tag == "h2" and heading.text() == HEADING
        assert f"{SUBJECT}「{gym.SUBJECT}」への答えを更新します" in lead.text()
        assert "案が、下に3つあります" in lead.text()

    def test_it_says_what_each_of_the_three_choices_means(self, base: Path) -> None:
        assert CHOICES_MEAN in _shown_text(_section(base))

    def test_a_choice_settles_what_is_written_and_how_it_is_spoken(
        self, base: Path
    ) -> None:
        assert (
            f"選ぶと、{SUBJECT}への答えに書く文と、顧客や読者に話すときの言い方が決まります。"
            in _shown_text(_section(base))
        )

    def test_it_comes_before_the_current_answer_to_the_subject(
        self, base: Path
    ) -> None:
        html = _html(base)

        assert html.index('id="strength"') < html.index('id="subject-answer"')


class TestNoStrengthIsChosenBeforeTheAnalystChooses:
    """US-1 AC 1."""

    def test_every_sentence_is_shown_with_no_choice_pressed(self, base: Path) -> None:
        sentences = _sentences(_section(base))

        assert len(sentences) == 3
        for sentence in sentences:
            pressed = [
                b.attrs["aria-pressed"] for b in _buttons(sentence, "data-choice")
            ]
            assert pressed == ["false", "false", "false"]

    def test_the_three_choices_are_offered_in_the_same_order(self, base: Path) -> None:
        (first, *_) = _sentences(_section(base))

        assert [b.text() for b in _buttons(first, "data-choice")] == [
            "言える",
            "示唆まで",
            "まだ言えない",
        ]
        assert ASK_STRENGTH in first.text()

    def test_the_proposal_from_the_records_is_hidden_until_a_choice(
        self, base: Path
    ) -> None:
        section = _section(base)
        proposed = [e for e in section.walk() if "data-after" in e.attrs]

        assert proposed
        assert all(_hidden(e, section) for e in proposed)
        assert "エージェントの案" not in _shown_text(section)
        assert "季節による偏りを、まだ数えていない。" not in _shown_text(section)

    def test_the_proposal_and_its_reason_follow_each_choice(self, base: Path) -> None:
        (first, *_) = _sentences(_section(base))
        after = {
            e.attrs["data-after"]: e.text()
            for e in first.walk()
            if "data-after" in e.attrs
        }

        assert after["suggested"] == (
            "分析の記録から見ると、エージェントの案も「示唆まで」です。"
            "理由: 季節による偏りを、まだ数えていない。"
        )
        assert after["stated"].startswith(
            "分析の記録から見ると、エージェントの案は「示唆まで」です。"
        )

    def test_what_a_choice_writes_is_hidden_until_it_is_chosen(
        self, base: Path
    ) -> None:
        section = _section(base)
        (first, *_) = _sentences(section)
        written = {
            e.attrs["data-written"]: e
            for e in first.walk()
            if "data-written" in e.attrs
        }

        assert set(written) == {"stated", "suggested", "undetermined"}
        assert all(_hidden(e, section) for e in written.values())
        assert "季節による偏りは、まだ数えていない" in written["suggested"].text()
        assert "（示唆まで）" in written["suggested"].text()
        assert "（言える）" in written["stated"].text()
        assert "まだ決められないこと" in written["undetermined"].text()


class TestOnlyTheSubjectIsShownInFull:
    """US-1 AC 2."""

    def test_the_sentence_of_the_subject_reads_without_opening_anything(
        self, base: Path
    ) -> None:
        shown = _shown_text(_section(base))

        assert "1. 入会から間もない月の退会が、それ以降の月より多い" in shown
        assert "2. 入会直後に声をかけた会員は、翌月も利用が続いていた" in shown
        assert "3. 料金プランによる退会の差は小さい" in shown

    def test_each_sentence_says_which_question_and_analysis_it_comes_from(
        self, base: Path
    ) -> None:
        (first, *_) = _sentences(_section(base))
        source, sentence, change, *_ = first.children

        assert source.text() == (
            "論点 GYM-Q02「退会は入会後のいつに多いか」を調べた、"
            "分析 GYM-H01 の結果から書く文です。"
        )
        assert sentence.text().startswith("1. ")
        assert change.text() == f"いまの答えの文「{gym.EARLY}」を、この文に書き換える案"

    def test_a_sentence_that_rewrites_nothing_says_it_is_added(
        self, base: Path
    ) -> None:
        (_, second, _) = _sentences(_section(base))

        assert "答えに新しく足す文の案" in second.text()

    def test_the_answer_below_is_folded_under_its_sentence(self, base: Path) -> None:
        (first, *_) = _sentences(_section(base))
        (folded,) = [
            e for e in first.walk() if e.tag == "details" and "data-below" in e.attrs
        ]

        assert folded.children[0].text() == (
            "この文のもとになった、論点 GYM-Q02 の答え（今回足す文と書き換える文）"
        )
        assert "退会の理由の自由記述は集めていない" in folded.text()
        assert BELOW_NOTE in folded.text()
        assert "退会の理由の自由記述は集めていない" not in _shown_text(_section(base))

    def test_no_strength_is_chosen_for_an_answer_below(self, base: Path) -> None:
        section = _section(base)

        assert not [b for b in _buttons(section, "data-choice") if _folded(b)]
        assert len(_buttons(section, "data-choice")) == 9

    def test_an_answer_no_sentence_comes_from_is_folded_with_its_count(
        self, base: Path
    ) -> None:
        folded = by_id(_section(base), "strength-below-only")

        assert folded.tag == "details"
        assert folded.children[0].text() == (
            f"{SUBJECT}の答えには文が無く、論点の答えにだけ書く文 1つ"
        )
        assert "論点 GYM-Q05「休会の制度は退会を減らすか」の答え" in folded.text()
        assert (
            "休会の制度を使った会員は、使わない会員より退会が少なかった"
            in folded.text()
        )

    def test_an_analysis_is_set_aside_in_one_place(self, base: Path) -> None:
        section = _section(base)
        first, second, third = _sentences(section)
        below_only = by_id(section, "strength-below-only")

        def set_aside(element: Element) -> list[str]:
            return [
                b.attrs["data-set-aside"] for b in _buttons(element, "data-set-aside")
            ]

        assert set_aside(first) == ["GYM-H01"]
        assert set_aside(second) == ["GYM-H02"]
        # The confirmation has ended: only a result awaiting its reflection is set aside.
        assert set_aside(third) == []
        assert set_aside(below_only) == ["GYM-H04"]
        assert f"分析 GYM-H01 の結果は、{SET_ASIDE}" in first.text()

    def test_a_later_sentence_of_the_same_analysis_points_to_the_first(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path / ".insight"
        gym.build(base)
        payload = gym.proposal()
        again = payload["sentences"][1]
        for variant in again["variants"]:
            variant["statements"][0]["cites"].append("GYM-H01-E03")
        assert proposal_io.propose(gym.THEME, base_dir=base, **payload)["written"]

        _, second, _ = _sentences(_section(base))

        assert [
            b.attrs["data-set-aside"] for b in _buttons(second, "data-set-aside")
        ] == ["GYM-H02"]
        assert (
            "（分析 GYM-H01 の結果を今回使わないときは、上の 1 の文で選ぶ）"
            in second.text()
        )

    def test_setting_aside_asks_what_is_wrong_with_the_result(self, base: Path) -> None:
        section = _section(base)
        boxes = {
            e.attrs["data-aside-box"]: e
            for e in section.walk()
            if "data-aside-box" in e.attrs
        }

        assert set(boxes) == {"GYM-H01", "GYM-H02", "GYM-H04"}
        assert all("hidden" in box.attrs for box in boxes.values())
        assert "この結果のどこが気になるか" in boxes["GYM-H01"].text()
        assert [e.tag for e in boxes["GYM-H01"].walk()].count("textarea") == 1


class TestTheResultsASentenceRestsOn:
    """US-1 AC 3."""

    def test_a_metric_reads_by_what_the_design_compares_with_value_and_count(
        self, base: Path
    ) -> None:
        (first, *_) = _sentences(_section(base))

        assert f"分析 GYM-H01 の結果: {gym.COMPARED} 5.0（1200件）" in first.text()

    def test_the_name_a_metric_has_in_the_records_is_not_shown(
        self, base: Path
    ) -> None:
        text = _section(base).text()

        assert "churn_gap" not in text
        assert "members" not in text
        assert "plan_gap" not in text

    def test_a_metric_the_design_says_nothing_of_is_counted(self, base: Path) -> None:
        (first, second, _) = _sentences(_section(base))

        assert "分析 GYM-H01 のほかの指標 1 個は、分析ノートで見る。" in first.text()
        assert "ほかの指標" not in second.text()

    def test_a_figure_reads_by_its_title_axes_and_how_to_read_it(
        self, base: Path
    ) -> None:
        (first, *_) = _sentences(_section(base))

        assert (
            "図 1「入会からの月数ごとの退会の割合」。"
            "軸の説明: 横: 入会からの月数、縦: 退会の割合（%）。"
            "図の読み方: 左の棒が高いほど、入会直後の退会が多い"
        ) in first.text()
        assert not [e for e in first.walk() if e.tag == "img"]

    def test_each_analysis_links_to_its_note_on_the_page(self, base: Path) -> None:
        root = parse(_html(base))
        (first, *_) = _sentences(by_id(root, "strength"))
        (link,) = [e for e in first.walk() if e.tag == "a"]

        assert link.text() == "分析 GYM-H01 の結果と図を、下の分析ノートで見る"
        assert link.attrs["href"].startswith("#")
        by_id(root, link.attrs["href"][1:])

    def test_the_records_a_sentence_cites_are_folded_with_their_count(
        self, base: Path
    ) -> None:
        (first, *_) = _sentences(_section(base))
        (records,) = [
            e for e in first.walk() if e.tag == "details" and "data-records" in e.attrs
        ]

        assert records.children[0].text() == (
            "この文のもとになった分析の記録を読む（分析 GYM-H01 の3件）"
        )
        assert "季節による偏りは、まだ数えていない" in records.text()

    def test_why_a_result_is_left_out_is_said_where_the_answer_below_cites_it(
        self, base: Path
    ) -> None:
        section = _section(base)
        (first, *_) = _sentences(section)
        (folded,) = [
            e for e in first.walk() if e.tag == "details" and "data-below" in e.attrs
        ]
        (cited,) = [
            li for li in folded.walk() if li.tag == "li" and "自由記述" in li.text()
        ]

        assert f"{SUBJECT}の答えのもとにしなかった理由: {_LEFT_OUT_WHY}" in cited.text()
        assert _LEFT_OUT_WHY not in _shown_text(section)

    def test_a_result_left_out_is_said_once(self, base: Path) -> None:
        section = _section(base)

        assert section.text().count("退会の理由の自由記述は集めていない") == 1
        assert section.text().count(_LEFT_OUT_WHY) == 1
        assert section.text().count("休会の制度を使った会員は") == 1
        assert not [
            e for e in section.walk() if e.attrs.get("id") == "strength-left-out"
        ]

    def test_a_statement_that_cites_nothing_left_out_gives_no_reason(
        self, base: Path
    ) -> None:
        (first, *_) = _sentences(_section(base))
        (folded,) = [
            e for e in first.walk() if e.tag == "details" and "data-below" in e.attrs
        ]

        assert folded.text().count("のもとにしなかった理由") == 1

    def test_a_review_is_advised_on_the_result_it_is_advised_for(
        self, base: Path
    ) -> None:
        first, second, _ = _sentences(_section(base))

        assert REVIEW_WHY in second.text()
        assert "レビュー" not in first.text()

    def test_the_advice_says_why_and_what_the_review_is(self) -> None:
        assert REVIEW_WHY == (
            "この結果は、先にレビューを受けることを勧めます。"
            "集計した数が正しいかを、同じデータの中で合計が合うかでしか確かめておらず、"
            "公表されている数や別の台帳の数とは比べていないためです。"
            "データを抜き出す期間や条件を間違えていても、この確かめ方では気づけません。"
        )
        assert REVIEW_WHAT == (
            "レビューでは、別のエージェントが分析ノート、計算結果、図を読み、"
            "比べ方が問いに合っているか、ほかの説明がつかないかを確かめて、コメントを残します。"
        )

    def test_the_review_is_asked_for_where_it_is_advised(self, base: Path) -> None:
        section = _section(base)
        _, second, _ = _sentences(section)
        (button,) = _buttons(section, "data-review")

        assert button in list(second.walk())
        assert button.text() == REVIEW_FIRST
        assert button.attrs["data-review"] == "GYM-H02"
        assert button.attrs["aria-pressed"] == "false"
        assert REVIEW_WHAT in second.text()
        assert "/analysis-review" not in section.text()

    def test_what_asking_for_the_review_does_is_said_only_once_it_is_asked(
        self, base: Path
    ) -> None:
        section = _section(base)
        (note,) = [e for e in section.walk() if "data-review-note" in e.attrs]

        assert note.text() == REVIEW_NOTE
        assert REVIEW_NOTE == (
            "レビューを受けるので、今回は答えを更新しません。"
            "どこまで言い切るかは、レビューの後にこの画面をもう一度出したときに選びます。"
            "まとめた文を貼ると、レビューが始まります。"
        )
        assert note.attrs["data-review-note"] == "GYM-H02"
        assert _hidden(note, section)

    def test_a_choice_can_be_taken_back(self, base: Path) -> None:
        section = _section(base)
        notes = [e for e in section.walk() if "data-undo" in e.attrs]

        assert len(notes) == 3
        assert all(
            note.text() == UNDO_NOTE and _hidden(note, section) for note in notes
        )
        assert UNDO_NOTE == "押した選び方をもう一度押すと、選んでいない状態に戻ります。"


class TestASentenceOnAConfirmationWithoutAVerdict:
    """US-2 AC 4, on the screen: stated cannot be chosen, and the reason is said."""

    def test_stated_cannot_be_pressed(self, base: Path) -> None:
        *_, third = _sentences(_section(base))
        stated, suggested, undetermined = _buttons(third, "data-choice")

        assert "disabled" in stated.attrs
        assert "disabled" not in suggested.attrs
        assert "disabled" not in undetermined.attrs

    def test_the_reason_names_the_analysis_and_where_it_stands(
        self, base: Path
    ) -> None:
        *_, third = _sentences(_section(base))

        assert (
            "この文は「言える」を選べません。もとになった分析 GYM-H03 は"
            "仮説を検証する分析で、まだ支持とも棄却とも判定していないからです"
            "（いまの判定: 結論できず）。"
        ) in third.text()

    def test_an_analysis_not_judged_yet_gives_no_verdict_in_the_reason(
        self, base: Path
    ) -> None:
        # The fixture ends the confirmation; one still running is written by hand.
        design = base / "designs" / "GYM-H03_hypothesis.yaml"
        design.write_text(
            design.read_text("utf-8").replace(
                "status: inconclusive", "status: analyzing"
            ),
            "utf-8",
        )

        *_, third = _sentences(_section(base))

        assert "まだ支持とも棄却とも判定していないからです。" in third.text()
        assert "いまの判定" not in third.text()

    def test_no_other_sentence_gives_that_reason(self, base: Path) -> None:
        first, second, _ = _sentences(_section(base))

        assert "選べません" not in first.text() + second.text()
        assert not [
            b
            for s in (first, second)
            for b in _buttons(s, "data-choice")
            if "disabled" in b.attrs
        ]

    def test_with_a_verdict_stated_can_be_pressed_and_the_verdict_is_shown(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path / ".insight"
        gym.build(base, verdict_of_h03="rejected")
        payload = gym.proposal(h03_has_verdict=True)
        assert proposal_io.propose(gym.THEME, base_dir=base, **payload)["written"]

        *_, third = _sentences(_section(base))

        assert not [b for b in _buttons(third, "data-choice") if "disabled" in b.attrs]
        assert "選べません" not in third.text()
        assert "分析 GYM-H03 の判定: 棄却" in third.text()

    def test_a_verdict_lost_after_the_proposal_stops_stated_and_says_why(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path / ".insight"
        gym.build(base, verdict_of_h03="rejected")
        payload = gym.proposal(h03_has_verdict=True)
        assert proposal_io.propose(gym.THEME, base_dir=base, **payload)["written"]
        # No command takes a verdict back: the file is edited by hand.
        design = base / "designs" / "GYM-H03_hypothesis.yaml"
        design.write_text(
            design.read_text("utf-8").replace(
                "status: rejected", "status: inconclusive"
            ),
            "utf-8",
        )

        *_, third = _sentences(_section(base))
        stated, *_ = _buttons(third, "data-choice")

        assert "disabled" in stated.attrs
        assert "この文は「言える」を選べません。" in third.text()


class TestWhichQuestionsASentenceComesFrom:
    """Read from the cites: the questions that link the analyses a sentence cites."""

    def _two_questions(self, tmp_path: Path) -> Path:
        base = tmp_path / ".insight"
        gym.build(base)
        payload = gym.proposal()
        second = payload["sentences"][1]
        for variant in second["variants"]:
            variant["statements"][0]["cites"].append("GYM-H01-E03")
        assert proposal_io.propose(gym.THEME, base_dir=base, **payload)["written"]
        return base

    def test_a_sentence_on_two_analyses_names_both_questions(
        self, tmp_path: Path
    ) -> None:
        _, second, _ = _sentences(_section(self._two_questions(tmp_path)))

        assert second.children[0].text() == (
            "論点 GYM-Q02「退会は入会後のいつに多いか」と"
            "論点 GYM-Q03「スタッフの声かけは利用を保つか」を調べた、"
            "分析 GYM-H02、分析 GYM-H01 の結果から書く文です。"
        )

    def test_the_answer_to_each_question_is_folded_under_it(
        self, tmp_path: Path
    ) -> None:
        _, second, _ = _sentences(_section(self._two_questions(tmp_path)))

        assert [
            e.attrs["data-below"]
            for e in second.walk()
            if e.tag == "details" and "data-below" in e.attrs
        ] == ["GYM-Q02", "GYM-Q03"]

    def test_an_analysis_only_the_answer_below_cites_is_set_aside_there(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path / ".insight"
        gym.build(base)
        payload = gym.proposal()
        payload["answers"][1]["statements"].append(
            {
                "kind": "claim",
                "text": "休会の制度を使った会員は、使わない会員より退会が少なかった",
                "cites": ["GYM-H04-E01"],
            }
        )
        tree_io.link_design(gym.THEME, "GYM-Q03", "GYM-H04", base_dir=base)
        assert proposal_io.propose(gym.THEME, base_dir=base, **payload)["written"]

        section = _section(base)
        _, second, _ = _sentences(section)
        (button,) = [
            b
            for b in _buttons(section, "data-set-aside")
            if b.attrs["data-set-aside"] == "GYM-H04"
        ]

        assert button in list(second.walk())
        assert _folded(button)


class TestTheScreenReadsTheProposal:
    """US-1 AC 4."""

    def test_a_theme_without_a_proposal_has_no_screen_and_no_script(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path / ".insight"
        gym.build(base)

        html = _html(base)

        assert 'id="strength"' not in html
        assert "<script" not in html

    def test_a_proposal_of_an_earlier_round_is_not_shown(self, base: Path) -> None:
        tree_io.answer(gym.THEME, answers=[gym.proposal()["answers"][1]], base_dir=base)

        assert 'id="strength"' not in _html(base)

    def test_rendering_writes_neither_the_proposal_nor_a_record(
        self, base: Path
    ) -> None:
        proposal = proposal_path(gym.THEME, base).read_bytes()
        tree = (base / "themes" / "GYM_tree.yaml").read_bytes()
        journal = design_io.journal_events("GYM-H01", base)

        _html(base)

        assert proposal_path(gym.THEME, base).read_bytes() == proposal
        assert (base / "themes" / "GYM_tree.yaml").read_bytes() == tree
        assert design_io.journal_events("GYM-H01", base) == journal

    def test_text_of_the_proposal_is_never_markup(self, tmp_path: Path) -> None:
        base = tmp_path / ".insight"
        gym.build(base)
        payload = gym.proposal()
        payload["sentences"][0]["reason"] = "<script>x()</script>"
        assert proposal_io.propose(gym.THEME, base_dir=base, **payload)["written"]

        html = _html(base)

        assert "<script>x()" not in html
        assert "&lt;script&gt;x()" in html


class TestTheScript:
    """US-1 AC 5: it shows, hides and gathers what the page holds, and sends nothing."""

    def _script(self, base: Path) -> str:
        (script,) = re.findall(r"<script>(.*?)</script>", _html(base), re.S)
        return script

    def test_it_holds_no_word_of_its_own(self, base: Path) -> None:
        assert not re.search(r"[^\x00-\x7f]", self._script(base))

    @pytest.mark.parametrize(
        "sends",
        [
            "fetch(",
            "XMLHttpRequest",
            "sendBeacon",
            "WebSocket",
            "EventSource",
            "import(",
            ".submit(",
            "location",
            "window.open",
            "postMessage",
            "http",
            "innerHTML",
            "eval(",
        ],
    )
    def test_the_page_sends_nothing_and_builds_no_markup(
        self, base: Path, sends: str
    ) -> None:
        assert sends not in self._script(base)

    def test_the_page_has_no_form_and_loads_nothing(self, base: Path) -> None:
        root = parse(_html(base))

        assert not [e for e in root.walk() if e.tag in ("form", "link", "iframe")]
        assert not [
            e
            for e in root.walk()
            if e.tag != "img" and {"src", "action", "formaction"} & set(e.attrs)
        ]

    def test_the_choices_are_gathered_into_one_text_on_the_page(
        self, base: Path
    ) -> None:
        section = _section(base)
        button = by_id(section, "strength-gather")
        gathered = by_id(section, "strength-gathered")

        assert button.text() == GATHER_BUTTON
        assert button.attrs.get("type") == "button"
        assert gathered.tag == "textarea"
        assert "readonly" in gathered.attrs and "hidden" in gathered.attrs
        assert (
            gathered.attrs["data-head"]
            == f"GYM の{SUBJECT}への答えを更新する案（{reflection(2)}）への返事"
        )
        assert ONCE_PASTED in section.text()

    def test_every_word_of_the_gathered_text_is_given_by_the_page(
        self, base: Path
    ) -> None:
        gathered = by_id(_section(base), "strength-gathered")

        for name in (
            "of-sentence",
            "set-aside",
            "view",
            "need-strength",
            "need-why",
            "done",
            "review",
            "done-review",
        ):
            assert gathered.attrs.get(f"data-{name}"), name

    def test_the_view_of_the_analyst_is_one_optional_box(self, base: Path) -> None:
        section = _section(base)
        view = by_id(section, "strength-view")

        assert view.tag == "textarea"
        assert "あなたの見立て（任意）" in squash(section.text())


class TestARoundThatChangesOnlyTheAnswersBelow:
    """No sentence of the subject changes: nothing to choose, an answer below to read."""

    @pytest.fixture
    def below_only(self, tmp_path: Path) -> Element:
        insight = tmp_path / ".insight"
        gym.build(insight)
        proposal_io.propose(gym.THEME, base_dir=insight, **gym.proposal_below_only())
        return _section(insight)

    def test_it_offers_no_choice_of_strength(self, below_only: Element) -> None:
        assert _sentences(below_only) == []
        assert _buttons(below_only, "data-choice") == []
        assert CHOICES_MEAN not in below_only.text()
        assert ASK_STRENGTH not in below_only.text()

    def test_it_says_first_that_the_subject_keeps_its_answer(
        self, below_only: Element
    ) -> None:
        heading, lead = below_only.children[0], below_only.children[1]

        assert heading.text() == HEADING_BELOW_ONLY
        assert (
            f"{SUBJECT}「{gym.SUBJECT}」への答えの文は、今回は変わりません"
            in lead.text()
        )

    def test_the_answer_below_is_laid_open(self, below_only: Element) -> None:
        folded = by_id(below_only, "strength-below-only")

        assert "open" in folded.attrs
        assert gym.PAUSE in folded.text()

    def test_its_analysis_can_be_set_aside_and_the_reply_gathered(
        self, below_only: Element
    ) -> None:
        set_aside = [
            b.attrs["data-set-aside"] for b in _buttons(below_only, "data-set-aside")
        ]

        assert set_aside == ["GYM-H04"]
        assert by_id(below_only, "strength-gather").text() == GATHER_BUTTON
        assert by_id(below_only, "strength-view").tag == "textarea"

    def test_it_says_that_the_reply_writes_the_answers_below(
        self, below_only: Element
    ) -> None:
        said = by_id(below_only, "strength-message").text()

        assert said == (
            "まとめた文をチャットに貼ると、そのとおりに論点への答えを書きます。"
            "貼るまでは、答えも分析の記録も変わりません。"
        )
