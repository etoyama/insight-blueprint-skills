"""Structure tests: what the proposal says to the customer, and who decides the warning.

Epic 38 US-6 (ADR-0081 2, 4, 5, 9). No Python test can drive the dialogue
agent, so these tests guard the load-bearing sentences of the step that writes
the proposal. What the page and the chat then say is tested on their output
(``tests/tree_io/test_render_spoken.py``, ``test_chat.py``).
"""

from __future__ import annotations

import re

from insight_blueprint.models.proposal import RoundProposal, StrengthVariant
from tests.skills._markdown import table_rows, unwrap
from tests.skills._reflection import reflection_section

SCREEN = "#### Before writing: the question"


def _screen() -> str:
    return unwrap(reflection_section(SCREEN))


def _fields() -> dict[str, str]:
    """Each field of the table of the proposal file, with what it takes."""
    return {
        name: row[1]
        for row in table_rows(reflection_section(SCREEN))
        for name in re.findall(r"`(\w+)`", row[0])
    }


class TestTheFileHoldsWhatIsSaid:
    def test_the_table_names_every_field_the_command_takes(self) -> None:
        # ``joined`` is written by ``tree_io join`` once the round is confirmed.
        written_by_the_command = {"theme_id", "round", "decisions", "chosen", "joined"}
        taken = set(RoundProposal.model_fields) - written_by_the_command

        assert taken <= set(_fields())
        assert "spoken" in set(StrengthVariant.model_fields) & set(_fields())

    def test_what_is_spoken_is_made_for_every_choice_before_one_is_chosen(
        self,
    ) -> None:
        """AC 1."""
        assert re.search(r"(?i)every variant holds its `spoken`", _fields()["spoken"])
        assert re.search(
            r"(?i)one answer for each choice that sentence holds",
            _fields()["expected_questions"],
        )

    def test_a_spoken_line_adds_nothing_the_statement_beside_it_does_not_say(
        self,
    ) -> None:
        """The condition of the analyst: the check does not stop it, so the step says it."""
        assert re.search(
            r"(?i)what is spoken says what the statements beside it say, in the words"
            r" a customer hears: never add a cause, an effect or a comparison those"
            r" statements do not state",
            _screen(),
        )
        assert re.search(
            r"(?i)a spoken line holds no number the statements beside it do not hold",
            _screen(),
        )

    def test_a_kept_statement_is_never_spoken_more_strongly_than_it_reads(
        self,
    ) -> None:
        assert re.search(
            r"(?i)a kept statement holds no strength the analyst chose, so say it as"
            r" it reads: never more surely",
            _screen(),
        )
        assert re.search(
            r"(?i)the analyst's view takes no entry", _fields()["spoken_kept"]
        )

    def test_spoken_kept_is_given_as_a_mapping_not_the_stored_list(self) -> None:
        """#402: the input shape differs from the shape saved in the file."""
        assert re.search(
            r"(?i)a mapping of `text` to how it is said, `\{text: spoken\}`,"
            r" not the list `\[\{text, spoken\}\]` the file stores",
            _fields()["spoken_kept"],
        )

    def test_the_expected_questions_are_five_at_most(self) -> None:
        """AC 3."""
        assert re.search(r"(?i)five at most", _fields()["expected_questions"])

    def test_what_cannot_be_said_yet_says_how_to_find_out(self) -> None:
        """AC 3."""
        assert re.search(
            r"(?i)`how_to_find_out`.*the command refuses an item without it",
            _fields()["not_yet"],
        )

    def test_an_item_names_the_sentences_it_bears_on_and_the_records_it_cites(
        self,
    ) -> None:
        """AC 4."""
        for name in ("expected_questions", "not_yet"):
            assert "`bears_on`" in _fields()[name] and "`cites`" in _fields()[name]

    def test_a_round_that_changes_no_sentence_of_the_subject_holds_none_of_them(
        self,
    ) -> None:
        assert re.search(
            r"(?i)when `sentences` is `\[\]`, leave out `spoken_kept`,"
            r" `expected_questions` and `not_yet`",
            _screen(),
        )


class TestTheWarningIsDecidedByTheOutput:
    """AC 4 (ADR-0072)."""

    def test_the_step_never_decides_whether_a_warning_is_shown(self) -> None:
        assert re.search(
            r"(?i)never decide yourself whether a warning is shown, and never write"
            r" one into a `reason`: the page and the chat warn from `bears_on` alone",
            _screen(),
        )

    def test_a_warning_stops_nothing(self) -> None:
        assert re.search(
            r"(?i)a warning stops no choice: the analyst may still state the sentence",
            _screen(),
        )
