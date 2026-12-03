"""Structure tests: an analyst who cannot open the page chooses in the chat.

Epic 38 US-5 (ADR-0072, Decision ``figures-reach-the-chat-only-when-asked-by-number``).
No Python test can drive the dialogue agent, so these tests guard the
load-bearing sentences of the question, and run the commands it shows against
the synthetic theme.
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path

import pytest

from skills._shared import tree_io
from tests import _strength_tree as gym
from tests.skills._markdown import unwrap
from tests.skills._reflection import reflection_section
from tests.skills._shown import run_shown_line, shown_in_markdown

SCREEN = "#### Before writing: the question"
CONFIRM = "#### Send the answers"
CHAT = "**Without the page.**"


def _chat_part() -> str:
    screen = reflection_section(SCREEN)
    start = screen.index(CHAT)
    return screen[start : screen.index("Wait for the reply.", start)]


def _reply_payload() -> dict:
    shown = re.search(r"```json\n(\{.*?\})\n```", _chat_part(), re.S)
    assert shown, "no reply is shown as JSON"
    return json.loads(shown[1])


@pytest.fixture
def proposed(tmp_path: Path) -> Path:
    base = tmp_path / ".insight"
    gym.build_with_proposal(base)
    return base


class TestTheQuestionOffersTheChat:
    """US-5 AC 1, AC 4."""

    def test_an_analyst_who_cannot_open_the_page_is_asked_only_to_say_so(
        self,
    ) -> None:
        asked = [
            text
            for text in shown_in_markdown(reflection_section(SCREEN))
            if "ページを開けないときは" in text
        ]

        assert len(asked) == 2
        for text in asked:
            assert "このチャットに出します" in text
            assert "同じ形で" not in text

    def test_the_chat_text_is_the_output_of_one_command_shown_as_it_is(
        self, proposed: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        part = unwrap(_chat_part())

        assert (
            run_shown_line(
                _chat_part().replace("{theme_id}", gym.THEME),
                "chat",
                proposed,
                monkeypatch,
            )
            == 0
        )
        assert "`text`" in part
        assert "as it is" in part
        assert "never reword" in part


class TestTheProposalComesOnlyAfterTheChoice:
    """US-5 AC 2."""

    def test_the_reply_is_shown_back_with_the_proposal_by_a_second_command(
        self,
        proposed: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        shown = re.search(
            r"^[ \t]*tree_io (chat [^\n<]+--with-reply)", _chat_part(), re.M
        )
        assert shown
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(_reply_payload())))
        capsys.readouterr()

        args = shown[1].replace("{theme_id}", gym.THEME).split()
        code = tree_io._main([*args, "--base-dir", str(proposed)])

        assert code == 0
        assert "エージェントの案" in json.loads(capsys.readouterr().out)["text"]

    def test_nothing_is_written_until_the_analyst_says_it_may_be(self) -> None:
        part = unwrap(_chat_part())

        assert "may be written" in part
        assert "runs again" in part


class TestAFigureIsSentOnlyWhenAsked:
    """US-5 AC 3, AC 4."""

    def test_the_line_before_sending_comes_from_the_output(self) -> None:
        part = unwrap(_chat_part())

        assert "`before_sending`" in part
        assert part.index("`before_sending`") < part.index("send that one file")
        assert "never send a figure the analyst did not name" in part

    def test_a_host_that_cannot_send_a_file_keeps_to_the_text(self) -> None:
        part = unwrap(_chat_part())

        assert "cannot send a file" in part
        assert "the text alone" in part


class TestTheChatReplyIsReadAsThePastedOne:
    """US-5 AC 5."""

    def test_the_reply_of_the_chat_names_what_the_confirmation_takes(self) -> None:
        confirmed = re.search(
            r"```json\n(\{.*?\})\n```",
            reflection_section("#### Before writing: the reply"),
            re.S,
        )
        assert confirmed
        taken = json.loads(confirmed[1])
        reply = _reply_payload()

        assert reply["round"] == taken["round"]
        assert reply["choices"] == taken["choices"]
        assert sorted(reply["set_aside"]) == taken["set_aside"]

    def test_what_the_confirmation_takes_is_passed_from_the_output(self) -> None:
        part = unwrap(_chat_part())

        assert "`confirm`" in part
        assert "`not_used_yet`" in part
        assert "Never build them yourself" in part

    def test_the_chat_reply_then_goes_on_as_a_pasted_one(self) -> None:
        part = unwrap(_chat_part())

        assert "as a reply pasted from the page" in part


class TestAPastedReplyTakesTheSameCommand:
    """Both paths read the reply with one command (Epic 38 gate, bug 5)."""

    def test_the_pasted_reply_is_read_by_the_command_of_the_chat(
        self,
        proposed: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        part = reflection_section("#### Before writing: the reply")
        shown = re.search(r"`tree_io (chat [^`]+--with-reply)`", part)
        assert shown
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(_reply_payload())))
        capsys.readouterr()

        args = shown[1].replace("{theme_id}", gym.THEME).split()
        code = tree_io._main([*args, "--base-dir", str(proposed)])

        assert code == 0
        assert json.loads(capsys.readouterr().out)["confirm"] is not None

    def test_what_is_sent_comes_from_its_output_on_either_path(self) -> None:
        part = unwrap(reflection_section("#### Before writing: the reply"))
        sent = unwrap(reflection_section(CONFIRM))

        assert "Never build them yourself" in part
        for name in ("`not_used_yet`", "`confirm`", "`decision`"):
            assert name in part
            assert name in sent
