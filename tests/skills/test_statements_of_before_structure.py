"""Structure tests: the statements of before are looked at again on the screen only.

Epic 38, Story 38.8 (US-7). A statement no new result bears on keeps its words
(Story 34.8). Two kinds of them are offered again, as sentences of the proposal
the analyst may leave unchosen: one the subject left undetermined whose question
is analysed now, which ``tree_io changes`` names, and a claim of the subject that
seems to say more than its records, which the agent reads (ADR-0078 7). No part
of the reflection asks about them apart from the screen, and a statement leaves
the answer only when the reply names it. The steps live in prose, so these tests
guard the load-bearing parts.
"""

from __future__ import annotations

import re

from skills._shared import strength_words
from tests.skills._markdown import said_together, unwrap
from tests.skills._reflection import BEFORE_WRITING, reflection_section

RESULTS = "#### Before writing: results no answer above rests on"
QUESTION = "#### Before writing: the question"
REPLY = "#### Before writing: the reply"


def _drafts() -> str:
    return unwrap(reflection_section("### Step T2: "))


def _part(heading: str) -> str:
    return unwrap(reflection_section(heading))


class TestTheDraftNeverFixesAClaimThatSaysMoreOnItsOwn:
    """US-7 AC 1: until the analyst chooses, a statement of before stays as it is."""

    def test_the_draft_keeps_such_a_claim_of_the_subject_and_the_proposal_raises_it(
        self,
    ) -> None:
        assert re.search(
            r"(?i)a claim of the subject's current answer that no new result bears on"
            r" and that seems to say more than the events it cites is sent as the"
            r" current answer has it[^.]*`raised_for`[^.]*`says_more`[^.]*ADR-0078 7\)\."
            r" Never weaken or drop it on your own\.",
            _drafts(),
        )

    def test_a_claim_whose_strength_was_chosen_and_a_view_are_not_raised(self) -> None:
        """AC 4: the mark of a strength is how a kept sentence is remembered."""
        assert said_together(
            _drafts(),
            "`strength`",
            "chosen by the analyst",
            "`analyst_view`",
            "neither is raised",
        )

    def test_a_claim_of_an_answer_below_stays_and_is_never_weakened(self) -> None:
        assert re.search(
            r"(?i)a claim of an answer below the subject that seems to say more stays"
            r" as it is[^.]*never weaken",
            _drafts(),
        )

    def test_a_claim_a_new_result_bears_on_is_rewritten_and_not_raised(self) -> None:
        """AC 5."""
        assert re.search(
            r"(?i)a claim a new result bears on is rewritten for that result[^.]*and is"
            r" not raised",
            _drafts(),
        )

    def test_a_kept_statement_is_changed_only_for_a_rule_or_a_violation(self) -> None:
        fixed = re.search(
            r"(?i)a statement no new result bears on is changed only where it breaks"
            r" a rule[^.]*\.",
            _drafts(),
        )
        assert fixed
        # Seeming to say more is no rule of the step, so it is no such break.
        assert re.search(r"breaks a rule of this step or where", fixed.group(0))


class TestTheCommandSaysWhichOpenPointIsLookedAtAgain:
    """US-7 AC 3: the output of the command decides, never the agent's reading."""

    def test_the_list_of_the_command_holds_the_statements_to_raise(self) -> None:
        part = _part(RESULTS)
        assert re.search(
            r"(?i)`analysed_since` holds each `undetermined` statement of the"
            r" subject's current answer whose question is analysed now",
            part,
        )

    def test_each_of_them_is_rewritten_by_a_sentence_of_the_proposal(self) -> None:
        part = _part(RESULTS)
        assert re.search(
            r'(?i)a sentence of the proposal rewrites each of them[^.]*`"raised_for":'
            r' \{"kind": "analysed_since"\}`',
            part,
        )
        assert re.search(r"(?i)`tree_io propose` refuses a proposal that leaves", part)

    def test_the_agent_never_decides_it(self) -> None:
        assert re.search(
            r"(?i)never decide yourself which `undetermined` statement is looked at"
            r" again",
            _part(RESULTS),
        )

    def test_the_fields_of_the_proposal_say_what_raised_for_takes(self) -> None:
        row = next(
            line
            for line in reflection_section(QUESTION).splitlines()
            if line.startswith("   | `raised_for`")
        )
        assert "`analysed_since`" in row and "`says_more`" in row and "`why`" in row
        # The reason of a reading is shown to the analyst as it is written.
        assert "that sentence alone" in row


class TestNothingButTheScreenAsksAboutAStatementOfBefore:
    """US-7 AC 4: what is asked before writing is the screen and its reply."""

    def test_the_parts_before_writing_are_the_list_the_screen_and_the_reply(
        self,
    ) -> None:
        assert BEFORE_WRITING == (RESULTS, QUESTION, REPLY)

    def test_every_choice_the_reflection_offers_is_one_of_the_screen(self) -> None:
        # A question that offers its own choices words them with 「から選べます」.
        asked = reflection_section(QUESTION) + reflection_section(REPLY)
        assert "から選べます" not in asked


class TestAStatementLeavesTheAnswerOnlyWhenTheReplyNamesIt:
    """US-7 AC 1, AC 2."""

    def test_the_reply_names_a_statement_to_take_out_by_its_text(self) -> None:
        reply = reflection_section(REPLY)
        assert f"{strength_words.GATHERED_REMOVED}: 「" in reply
        assert re.search(r"(?i)`removed`[^.]*by its text", unwrap(reply))

    def test_the_agent_never_takes_one_out(self) -> None:
        assert re.search(
            r"(?i)never take a statement out of the answer yourself", _part(REPLY)
        )

    def test_a_raised_sentence_without_a_line_stays_as_it_is(self) -> None:
        assert re.search(
            r"(?i)a sentence raised for another look that has no line is left"
            r" unchosen[^.]*the statement it would rewrite stays",
            _part(REPLY),
        )

    def test_the_confirmation_is_sent_the_removed_statements(self) -> None:
        sent = unwrap(reflection_section("#### Send the answers"))
        assert re.search(r"(?i)`removed` holds the text of each statement", sent)

    def test_the_reply_of_the_chat_holds_them_too(self) -> None:
        chat = _part(QUESTION)
        assert re.search(r"(?i)the texts of the statements taken out", chat)
        assert '"removed": [' in reflection_section(QUESTION)
