"""Tests of the next decision on the strength screen (Epic 38 US-8 AC 5).

The next decision is taken in the same reply as the strengths: the page and
the chat offer the question to look into next, each with how it stands to the
questions the last decision named, and the reason. Not choosing is a choice
too, and then no decision is written.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.tree import TreeDecisionKind
from skills._shared import proposal_io, tree_io
from skills._shared.strength_read import strength_screen_of
from skills._shared.strength_screen import StrengthScreen
from skills._shared.strength_words import (
    GATHERED_NEXT,
    NEED_NEXT_WHY,
    NEXT_LABEL,
    NEXT_NOTE,
    NOT_DECIDED,
    next_option_line,
)
from tests import _strength_tree as gym
from tests._tree_page import by_id, parse, squash

CHOICES = {"1": "suggested", "2": "stated", "3": "undetermined"}


@pytest.fixture
def started(tmp_path: Path) -> Path:
    """GYM after a first decision on GYM-Q02, with the proposal of the round after it."""
    base = tmp_path / ".insight"
    gym.build(base)
    tree_io.decide(
        gym.THEME, kind="start", node_id="GYM-Q02", reason="最初に", base_dir=base
    )
    assert proposal_io.propose(gym.THEME, base_dir=base, **gym.proposal())["written"]
    return base


def _screen(base: Path) -> StrengthScreen:
    screen = strength_screen_of(gym.THEME, base)
    assert screen is not None
    return screen


def _html(base: Path) -> str:
    return Path(tree_io.render(gym.THEME, base_dir=base)["path"]).read_text("utf-8")


def _reply(**over: object) -> dict:
    return {"round": 2, "choices": CHOICES} | over


class TestTheOptionsComeFromTheLastDecision:
    def test_each_question_is_offered_with_how_it_stands_to_the_last_decision(
        self, started: Path
    ) -> None:
        options = [(o.kind, o.node_id) for o in _screen(started).next_options]

        assert options == [
            (TreeDecisionKind.deepen, "GYM-Q02"),
            (TreeDecisionKind.return_, "GYM-Q03"),
            (TreeDecisionKind.return_, "GYM-Q04"),
            (TreeDecisionKind.return_, "GYM-Q05"),
            (TreeDecisionKind.close, "GYM-Q02"),
        ]

    def test_a_tree_without_a_decision_offers_none(self, tmp_path: Path) -> None:
        base = tmp_path / ".insight"
        gym.build_with_proposal(base)

        assert _screen(base).next_options == ()
        assert 'id="strength-next"' not in _html(base)

    def test_an_option_says_the_kind_the_question_and_its_text(
        self, started: Path
    ) -> None:
        option = _screen(started).next_options[1]

        assert (
            next_option_line(option)
            == "親に戻る: GYM-Q03 スタッフの声かけは利用を保つか"
        )


class TestThePageTakesItWithTheStrengths:
    def test_not_deciding_comes_first_and_every_option_follows(
        self, started: Path
    ) -> None:
        select = by_id(parse(_html(started)), "strength-next")
        options = [n for n in select.walk() if n.tag == "option"]

        assert squash(options[0].text()) == NOT_DECIDED
        assert options[0].attrs.get("value") == ""
        assert [squash(o.text()) for o in options[1:]] == [
            next_option_line(o) for o in _screen(started).next_options
        ]

    def test_it_says_what_is_decided_and_asks_the_reason(self, started: Path) -> None:
        section = squash(by_id(parse(_html(started)), "strength").text())

        assert NEXT_LABEL in section
        assert NEXT_NOTE in section
        assert 'id="strength-next-why"' in _html(started)

    def test_the_gathered_text_takes_its_words_from_the_page(
        self, started: Path
    ) -> None:
        out = by_id(parse(_html(started)), "strength-gathered")

        assert out.attrs.get("data-next") == GATHERED_NEXT
        assert out.attrs.get("data-no-next") == NOT_DECIDED
        assert out.attrs.get("data-need-next-why") == NEED_NEXT_WHY


class TestTheChatTakesItInTheSameReply:
    def test_the_options_and_the_line_of_the_reply_are_said(
        self, started: Path
    ) -> None:
        text = tree_io.chat(gym.THEME, base_dir=started)["text"]

        assert NEXT_LABEL in text
        for option in _screen(started).next_options:
            assert next_option_line(option) in text
        assert f"{GATHERED_NEXT}: " in text

    def test_a_decision_with_its_reason_is_given_for_tree_io_decide(
        self, started: Path
    ) -> None:
        decision = {
            "kind": "return",
            "node_id": "GYM-Q03",
            "reason": "声かけを先に確かめる",
        }

        said = tree_io.chat(
            gym.THEME, reply=_reply(decision=decision), base_dir=started
        )

        assert said["decision"] == decision
        assert said["confirm"] is not None
        assert "decision" not in said["confirm"]
        assert (
            f"{GATHERED_NEXT}: 親に戻る GYM-Q03（理由: 声かけを先に確かめる）"
            in said["text"]
        )

    def test_without_one_no_decision_is_given(self, started: Path) -> None:
        said = tree_io.chat(gym.THEME, reply=_reply(), base_dir=started)

        assert said["decision"] is None
        assert f"{GATHERED_NEXT}: {NOT_DECIDED}" in said["text"]

    def test_a_decision_without_a_reason_is_said_to_lack_it(
        self, started: Path
    ) -> None:
        decision = {"kind": "deepen", "node_id": "GYM-Q02", "reason": " "}

        said = tree_io.chat(
            gym.THEME, reply=_reply(decision=decision), base_dir=started
        )

        assert said["confirm"] is None
        assert said["decision"] is None
        assert NEED_NEXT_WHY in said["text"]

    def test_a_decision_the_screen_does_not_offer_is_refused(
        self, started: Path
    ) -> None:
        decision = {"kind": "deepen", "node_id": "GYM-Q03", "reason": "続ける"}

        with pytest.raises(ValueError, match="decision"):
            tree_io.chat(gym.THEME, reply=_reply(decision=decision), base_dir=started)


class TestTheReasonIsSaidAsItIsWritten:
    def test_a_reason_over_two_lines_is_said_and_given_on_one(
        self, started: Path
    ) -> None:
        """Review of 38.9: the line said the raw reason, the decision the joined one."""
        decision = {"kind": "deepen", "node_id": "GYM-Q02", "reason": "季節を\n数える"}

        said = tree_io.chat(
            gym.THEME, reply=_reply(decision=decision), base_dir=started
        )

        assert said["decision"]["reason"] == "季節を 数える"
        assert f"{GATHERED_NEXT}: 深める GYM-Q02（理由: 季節を 数える）" in said["text"]


class TestTheChoiceFitsANarrowScreen:
    def test_the_select_never_grows_past_the_width_of_the_page(
        self, started: Path
    ) -> None:
        """A long option widened the page past 375px (PM's check of 38.9)."""
        html = _html(started)

        assert ".strength select { width: 100%; max-width: 100%;" in html
