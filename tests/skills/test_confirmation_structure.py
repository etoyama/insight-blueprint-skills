"""Structure tests: the walk stops once before the answers, and one confirmation writes them.

Epic 38 US-4 (ADR-0078 9, 10, 14 to 16). No Python test can drive the dialogue
agent, so these tests guard the load-bearing sentences of the steps, and run the
commands they show against a synthetic tree.
"""

from __future__ import annotations

import io
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from skills._shared import design_io, design_journal, strength_words, tree_io
from skills._shared.tree_proposal import load_proposal
from tests import _strength_tree as gym
from tests.skills._auto import auto_step, step_item
from tests.skills._markdown import said_together, section, unwrap
from tests.skills._reflection import reflection_section
from tests.skills._shown import (
    DESIGN_PIPED,
    PIPED,
    SHOWN_FILES,
    shown_in_markdown,
)
from tests.skills._skill_text import skill_section

SCREEN = "#### Before writing: the question"
REPLY = "#### Before writing: the reply"
CONFIRM = "#### Send the answers"


def _after_the_marks(confirm: str) -> str:
    """The confirmation from its second command on: ``PIPED`` reads from the first echo."""
    return confirm[confirm.index("2. Write the answers") :]


def _part(heading: str) -> str:
    return unwrap(reflection_section(heading))


class TestTheWalkAsksOnlyWhatTheScreenCannot:
    """AC 1: an exploration of the walk is not asked how it ends."""

    def test_the_position_says_what_is_asked_first_and_when_the_screen_comes(
        self,
    ) -> None:
        locate = unwrap(auto_step("### Step 1: "))
        assert "`ask_first`" in locate and "`screen`" in locate
        assert "Never work out yourself which analysis is asked first" in locate

    def test_the_reflection_of_one_design_runs_only_for_what_is_asked_first(
        self,
    ) -> None:
        item = step_item("### Step 3: ", "reflection")
        assert "only for a design of `ask_first`" in item
        assert "is not asked how it ends" in item

    def test_the_endings_of_a_round_of_several_nodes_ask_only_what_is_asked_first(
        self,
    ) -> None:
        endings = unwrap(skill_section("analysis-auto", "### Step 3H: "))
        asked = endings[endings.index("**endings**") :]
        assert "(`awaiting_reflection`, the designs of `ask_first`)" in asked
        assert "Ask nothing about a design that is not in `ask_first`" in asked
        assert "When `ask_first` is empty and `screen` is true" in asked

    def test_the_theme_reflection_is_entered_when_the_screen_is_due(self) -> None:
        item = step_item("### Step 3: ", "theme reflection")
        assert "`screen` is true" in item
        assert "however many replies it takes" in item

    def test_a_reflection_called_on_its_own_keeps_its_ending(self) -> None:
        """Scope: `/analysis-reflection {design_id}` on its own still ends an exploration."""
        start = unwrap(reflection_section("### Step 1: Load Design + Journal"))
        assert "Called on its own, this reflection asks how the design ends" in start
        assert "Inside the walk of `/analysis-auto`" in start
        assert "`ask_first`" in start


class TestTheScreenIsShownFromThePosition:
    """AC 2."""

    def test_step_t1_reads_whether_the_screen_is_shown(self) -> None:
        load = _part("### Step T1: ")
        assert "`screen`" in load
        assert "Never work out yourself whether the screen is shown" in load

    def test_a_round_whose_analyses_were_all_stopped_keeps_its_own_way(self) -> None:
        load = _part("### Step T1: ")
        assert "今回任せた分析はどれも止めたので、" in reflection_section(
            "### Step T1: "
        )
        assert "`screen` is false" in load

    def test_an_analysis_not_used_yet_is_never_answered_from(self) -> None:
        load = _part("### Step T1: ")
        assert "`not_used_yet`" in load and "`not_used_reason`" in load

    def test_the_proposal_is_written_and_shown_before_anything_is_asked(self) -> None:
        screen = _part(SCREEN)
        assert screen.index("tree_io propose --theme") < screen.index(
            "tree_io render --theme"
        )
        assert "writes nothing but the proposal" in screen

    def test_the_question_is_one_gate_however_many_replies_it_takes(self) -> None:
        assert "the same question going on" in _part(REPLY)


class TestNothingChangesUntilTheAnalystConfirms:
    """AC 3."""

    def test_no_record_is_written_before_the_reply(self) -> None:
        screen = _part(SCREEN)
        assert said_together(
            screen,
            "until the reply",
            "never run",
            "`tree_io answer`",
            "`tree_io confirm`",
            "`design_io not-used-yet`",
            "`design_io transition`",
        )

    def test_a_sentence_without_a_choice_is_asked_for_and_never_chosen_for(
        self,
    ) -> None:
        reply = _part(REPLY)
        assert said_together(reply, "never choose for the analyst")
        assert said_together(reply, "ask for the missing choice")

    def test_the_view_is_written_as_the_analyst_wrote_it_and_confirmed_once(
        self,
    ) -> None:
        reply = _part(REPLY)
        assert "exactly as the analyst wrote it" in reply
        assert "tree_io confirm --theme {theme_id} --dry-run" in reply
        assert "Ask once" in reply

    def test_a_reply_that_asks_for_a_review_writes_nothing(self) -> None:
        reply = _part(REPLY)
        assert strength_words.GATHERED_REVIEW in reflection_section(REPLY)
        assert "write no answer" in reply
        assert "/analysis-review {design_id}" in reply
        assert "run `tree_io propose` again" in reply

    def test_a_review_is_advised_only_for_an_analysis_not_finished(self) -> None:
        # /analysis-review refuses a finished analysis (found on real data).
        screen = _part(SCREEN)
        assert "not finished yet: a finished analysis is not reviewed" in screen

    def test_the_analyst_runs_the_review_and_comes_back(self) -> None:
        # Every skill is disable-model-invocation: the Skill tool refuses a
        # review, so the reply sends the analyst to run it (found on real data).
        reply = unwrap(_part(REPLY))
        assert re.search(r"(?<!to )\b[Rr]un `/analysis-", reply) is None
        assert "Ask the analyst to run `/analysis-review {design_id}`" in reply
        assert "`/analysis-reflection {theme_id}` again" in reply
        assert "ask the analyst to run `/analysis-revision`" in reply

    def test_an_analysis_a_review_holds_stops_the_confirmation(self) -> None:
        reply = _part(REPLY)
        assert "`in_review`" in reply and "`revision_requested`" in reply
        assert "/analysis-revision" in reply


class TestTheConfirmationWritesInOneOrder:
    """AC 4, AC 5."""

    def test_the_marks_come_first_then_the_answers_then_the_endings(self) -> None:
        confirm = _part(CONFIRM)
        assert (
            confirm.index("design_io not-used-yet")
            < confirm.index("| tree_io confirm --theme")
            < confirm.index("--target explored")
        )

    def test_every_exploration_of_the_round_ends_but_those_not_used_yet(
        self,
    ) -> None:
        confirm = _part(CONFIRM)
        assert "whether or not an answer cites it" in confirm
        assert "An analysis not used yet stays as it is" in confirm

    def test_no_conclusion_is_written_for_an_exploration_ended_here(self) -> None:
        assert "Record no `conclude` event" in _part(CONFIRM)

    def test_the_same_reply_goes_through_again_after_a_stop(self) -> None:
        confirm = _part(CONFIRM)
        assert "run them again from the first, with the same reply" in confirm
        assert "adds no round" in confirm

    def test_the_tree_is_never_written_by_hand(self) -> None:
        assert "with the Write or Edit tool" in _part(CONFIRM)


class TestTheShownCommandsRun:
    """What the steps show is what the library takes."""

    @pytest.fixture
    def proposed(self, tmp_path: Path) -> Path:
        base = tmp_path / ".insight"
        gym.build_with_proposal(base)
        # The next decision of the reply leaves the question the last decision named.
        tree_io.decide(
            gym.THEME, kind="start", node_id="GYM-Q02", reason="最初に", base_dir=base
        )
        return base

    def test_the_confirmation_as_shown_writes_the_round_and_ends_the_explorations(
        self, proposed: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        confirm = reflection_section(CONFIRM)
        (mark,) = DESIGN_PIPED.finditer(confirm)
        monkeypatch.setattr("sys.stdin", io.StringIO(mark["payload"]))
        assert (
            design_io._main([*mark["args"].split(), "--base-dir", str(proposed)]) == 0
        )
        write, decide, join = PIPED.finditer(_after_the_marks(confirm))
        monkeypatch.setattr("sys.stdin", io.StringIO(write["payload"]))
        assert tree_io._main([*write["args"].split(), "--base-dir", str(proposed)]) == 0
        end = re.search(r"^[ \t]*design_io (transition [^\n]+)$", confirm, re.M)
        assert end
        assert design_io._main([*end[1].split(), "--base-dir", str(proposed)]) == 0
        # The decision and the connected answer come after the answers (US-8 AC 3, 5).
        for shown in (decide, join):
            monkeypatch.setattr("sys.stdin", io.StringIO(shown["payload"]))
            args = [*shown["args"].split(), "--base-dir", str(proposed)]
            assert tree_io._main(args) == 0

        tree = tree_io.load_tree_model(gym.THEME, proposed)
        assert tree.current_round() == 2
        assert load_proposal(gym.THEME, proposed).chosen is not None
        assert load_proposal(gym.THEME, proposed).joined is not None
        assert tree.decisions[-1].kind.value == "return"
        assert (
            design_journal.stage_reading("GYM-H01", proposed).stage.value == "finished"
        )
        assert (
            design_journal.stage_reading("GYM-H02", proposed).stage.value
            == "not_used_yet"
        )

    def test_the_reply_shown_is_the_text_the_page_gathers(self) -> None:
        reply = reflection_section(REPLY)
        shown = PIPED.search(_after_the_marks(reflection_section(CONFIRM)))
        assert shown
        written = json.loads(shown["payload"])
        head = strength_words.gathered_head(
            SimpleNamespace(theme_id=gym.THEME, round=written["round"])
        )
        assert head in reply
        for line in (
            f"1 {strength_words.GATHERED_SENTENCE}: ",
            f"GYM-H02 {strength_words.GATHERED_SET_ASIDE}: ",
            f"{strength_words.GATHERED_VIEW}: ",
        ):
            assert line in reply


class TestARoundThatChangesNoSentenceOfTheSubject:
    """A round with nothing to choose still ends, and one with answers below is confirmed."""

    def test_a_round_that_changes_nothing_shows_no_screen_and_writes_no_answer(
        self,
    ) -> None:
        screen = _part(SCREEN)
        assert (
            "(`statement_changes` is empty), show no screen and write no answer, "
            "no mark and no proposal" in screen
        )

    def test_its_explorations_end_without_a_question(self) -> None:
        screen = _part(SCREEN)
        nothing = screen[screen.index("**A round that changes nothing.**") :]
        nothing = nothing[: nothing.index("1. Write the proposal")]
        assert "design_io transition --id {design_id} --target explored" in nothing
        assert "Ask nothing about them and record no `conclude` event" in nothing
        assert "go to Step T5" in nothing

    def test_the_analyst_is_told_so_with_the_way_to_each_analysis_note(self) -> None:
        shown = shown_in_markdown(reflection_section(SCREEN))
        told = next(text for text in shown if "変わらない。" in text)
        assert told == (
            "今回の結果では、主題の答えも論点の答えも変わらない。結果は分析ノートで見られる。"
            "分析ノート: {path}#{anchor}"
        )

    def test_a_round_that_changes_only_answers_below_holds_no_sentence(self) -> None:
        screen = _part(SCREEN)
        assert "`sentences` is `[]`" in screen
        assert "the page asks for no choice of strength" in screen

    def test_its_question_says_that_the_subject_keeps_its_answer(self) -> None:
        shown = shown_in_markdown(reflection_section(SCREEN))
        lead = next(text for text in shown if strength_words.HEADING_BELOW_ONLY in text)
        assert lead.index("主題への答えの文は、今回は変わりません。") < lead.index(
            strength_words.GATHER_BUTTON
        )
        assert "貼るまでは、答えも分析の記録も変わりません。" in lead

    def test_its_reply_holds_no_choice(self) -> None:
        assert "holds no `N の文` line, and `choices` is `{}`" in _part(REPLY)


class TestTheWordsShownAreRead:
    def test_the_file_of_the_question_is_in_the_list_of_shown_files(self) -> None:
        assert "skills/analysis-reflection/references/theme-ask.md" in SHOWN_FILES

    def test_the_lead_of_the_question_says_what_is_decided_first(self) -> None:
        """ADR-0077: what is decided, what is laid out, what the answer does."""
        shown = shown_in_markdown(reflection_section(SCREEN))
        lead = next(text for text in shown if strength_words.HEADING in text)
        assert lead.index("顧客や読者にどこまで言い切るか") < lead.index(
            strength_words.GATHER_BUTTON
        )
        assert "貼るまでは、答えも分析の記録も変わりません。" in lead

    def test_step_t3_names_its_parts_in_the_order_they_run(self) -> None:
        order = section(
            (
                Path(__file__).resolve().parents[2]
                / "skills/analysis-reflection/references/theme-reflection.md"
            ).read_text(encoding="utf-8"),
            "### Step T3: ",
        )
        headings = re.findall(r"^#### (.+)$", order, re.M)
        assert headings == [
            "Before writing: results no answer above rests on",
            "Before writing: the question",
            "Before writing: the reply",
            "Send the answers",
        ]
