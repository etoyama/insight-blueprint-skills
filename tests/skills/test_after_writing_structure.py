"""Structure tests of the theme reflection once the answers are written (Epic 38 US-8).

The reply to the screen holds the next decision with the strengths (AC 5); it
is written after the answers, once. The connected answer is written after
the decision (AC 3). After writing, the chat says what ``tree_io chat`` gives,
as it is (AC 1, AC 2), and the decision is not asked again. ``/tree-upload``
sends the page ``tree_io render --upload`` wrote (AC 4).
"""

from __future__ import annotations

import re

from insight_blueprint.models.tree import TreeDecisionKind
from skills._shared.tree_words import DECISION_LABELS
from tests.skills._markdown import unwrap
from tests.skills._reflection import reflection_section
from tests.skills.test_skill_structure import _read_skill

REPLY = "#### Before writing: the reply"
SEND = "#### Send the answers"
PRESENT = "### Step T5: "
DECIDE = "### Step T7: "


def _reply() -> str:
    return unwrap(reflection_section(REPLY))


def _send() -> str:
    return unwrap(reflection_section(SEND))


def _present() -> str:
    return unwrap(reflection_section(PRESENT))


class TestTheReplyHoldsTheNextDecision:
    def test_the_line_of_the_next_decision_names_the_kind_and_the_question(
        self,
    ) -> None:
        words = " | ".join(
            DECISION_LABELS[k]
            for k in (
                TreeDecisionKind.deepen,
                TreeDecisionKind.return_,
                TreeDecisionKind.close,
            )
        )
        assert (
            f"`次に調べる論点: {{{words}}} {{node_id}}（理由: {{reason}}）`" in _reply()
        )

    def test_not_deciding_writes_no_decision(self) -> None:
        assert re.search(r"`次に調べる論点: まだ決めない`[^.]*no decision", _reply())

    def test_the_chat_gives_the_decision_and_it_is_never_built_from_the_reply(
        self,
    ) -> None:
        ask = unwrap(reflection_section("#### Before writing: the question"))
        assert re.search(r"`decision`[^.]*`tree_io decide`", ask)

    def test_a_reason_that_rests_on_records_is_read_back_once_before_it_is_written(
        self,
    ) -> None:
        reply = _reply()
        assert re.search(r"(?i)\*\*The next decision\.\*\*", reply)
        assert re.search(r"(?i)cannot be changed or removed", reply)
        assert re.search(r"(?i)with the question of the view", reply)
        assert re.search(r"(?i)without `cites`[^.]*nothing is asked", reply)


class TestTheDecisionIsWrittenAfterTheAnswersOnce:
    def test_it_is_the_fourth_command_after_the_explorations_end(self) -> None:
        send = _send()
        assert send.index("design_io transition") < send.index("tree_io decide")

    def test_it_is_skipped_once_the_confirmation_says_it_is_decided(self) -> None:
        assert re.search(r"`decided` is `true`[^.]*skip", _send())

    def test_the_connected_answer_is_written_after_the_decision(self) -> None:
        send = _send()
        assert send.index("tree_io decide") < send.index("tree_io join")

    def test_a_connected_answer_that_fails_is_not_written_again(self) -> None:
        assert re.search(r"(?i)exit code 3[^.]*keeps nothing[^.]*never write", _send())


class TestAfterWritingTheChatSaysWhatTheCommandGives:
    def test_it_runs_the_chat_after_the_render(self) -> None:
        present = _present()
        assert "`tree_io chat --theme {theme_id}`" in present
        assert re.search(r"(?i)show `text` as it is", present)

    def test_it_never_lays_out_the_answers_below_itself(self) -> None:
        assert re.search(r"(?i)never compare the answers yourself", _present())

    def test_a_round_without_the_screen_keeps_the_layout_of_the_answers(
        self,
    ) -> None:
        """A round that wrote no answer has no confirmed proposal to say."""
        assert re.search(
            r"(?i)every other round[^.]*shown as the layout below", _present()
        )

    def test_a_statement_left_out_of_a_draft_is_said_before_writing(self) -> None:
        assert re.search(
            r"(?i)a confirmation writes every statement of the reply or none",
            _present(),
        )


class TestTheDecisionIsNotAskedAgain:
    def test_a_round_confirmed_on_the_screen_asks_no_decision(self) -> None:
        decide = unwrap(reflection_section(DECIDE))
        assert re.search(r"(?i)the reply to the screen took the decision", decide)

    def test_an_answer_heard_from_a_person_is_asked_for_in_one_line(self) -> None:
        decide = unwrap(reflection_section(DECIDE))
        assert "人に聞いた答えがあれば、このチャットに書いてください。" in decide


class TestTheUploadSendsThePageWithoutWhatIsSaid:
    def test_it_renders_the_page_to_upload(self) -> None:
        skill = _read_skill("tree-upload")
        assert "`tree_io render --theme {theme_id} --upload`" in skill
        assert "_tree_upload.html" in skill
