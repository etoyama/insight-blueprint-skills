"""Structure tests: the theme reflection takes the view and recommends the evidence.

Epic 36, Story 36.3 (US-1 AC 1 and AC 4, US-2 AC 2 to AC 4). Before the answer of the
subject is written, the analyst is asked how the results of the round bear on it, in
their own words (ADR-0068). The results the answers above do not rest on are then
split by the code into the ones new to the list and the ones shown in an earlier
round; the agent recommends from the new ones with a reason, and the earlier ones
are a count (ADR-0069). An answer rests on a result from below only after the analyst
confirmed it. The steps live in prose, so these tests guard the load-bearing parts.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from insight_blueprint.models.tree import AnswerStatement
from skills._shared import tree_io
from skills._shared.tree_changes import UncitedBelow
from tests import _wide_tree
from tests.skills._auto import gate_row, round_item
from tests.skills._markdown import table_row, unwrap
from tests.skills._reflection import before_writing, reflection_section

VIEW = "#### Before writing: the reply"
OFFER = "#### Before writing: results no answer above rests on"
SEND = "#### Send the answers"

SHOWN_BEFORE = "前の回までに見せて、答えに入れなかった分析結果"
YOUR_VIEW = "あなたの見立て"
WITH_ANSWERS = "tree_io changes --theme {theme_id} --with-answers < {file}"


def _write() -> str:
    return reflection_section("### Step T3: ")


def _view() -> str:
    return reflection_section(VIEW)


def _offer() -> str:
    return before_writing()


def _send() -> str:
    return reflection_section(SEND)


def _drafts() -> str:
    return unwrap(reflection_section("### Step T2: "))


def _present() -> str:
    return reflection_section("### Step T5: ")


def _shown(prose: str) -> str:
    """Every Japanese run of a section: the text the analyst reads."""
    return " ".join(re.findall(r"[぀-ヿ一-鿿「」、。（）・]+", prose))


class TestTheViewOfTheSubjectIsAskedBeforeItsAnswerIsWritten:
    """US-1 AC 1."""

    def test_the_question_never_says_cite_event_or_node_below(self) -> None:
        shown = _shown(_view())
        for inner in ("引用", "出来事", "下の論点", "分析者の見立て"):
            assert inner not in shown

    def test_the_view_becomes_one_statement_in_the_analysts_words(self) -> None:
        view = unwrap(_view())
        kept = re.search(
            r"(?i)the view becomes one statement[^.]*exactly as the analyst wrote it"
            r"[^.]*\.",
            view,
        )
        assert kept
        assert '`"analyst_view": true`' in kept.group(0)
        assert re.search(r"(?i)never reword, shorten, split or merge it", view)

    def test_the_statement_it_shows_is_one_the_tree_accepts(self) -> None:
        shown = re.search(r'\{"kind": [^\n]*"analyst_view": true\}', _view())
        assert shown, "no statement with the mark is shown"
        statement = AnswerStatement.model_validate(json.loads(shown.group(0)))
        assert statement.analyst_view is True

    def test_the_agent_places_the_view_and_the_analyst_confirms_the_place(
        self,
    ) -> None:
        assert (
            "置く所: {これまでわかっていること | 注意すべきこと | まだ決められないこと}"
            in (_offer())
        )


class TestTheAgentNeverRewordsTheAnalystsView:
    """US-1 AC 4."""

    def test_a_later_round_sends_it_character_for_character(self) -> None:
        kept = re.search(
            r"(?i)a statement with `analyst_view` is sent character for character"
            r"[^.]*\.",
            _drafts(),
        )
        assert kept
        assert "every later round" in kept.group(0)

    def test_no_rule_of_the_draft_lets_the_agent_change_it(self) -> None:
        assert re.search(
            r"(?i)where a rule of this step, a new result or a new 主題 would change"
            r" it, ask the analyst",
            _drafts(),
        )
        assert re.search(
            r"(?i)changes only when the analyst says how it now reads", _drafts()
        )

    def test_a_violation_of_it_is_asked_and_never_rewritten(self) -> None:
        send = unwrap(_offer())
        asked = re.search(
            r"(?i)a statement with `analyst_view` that violates is never rewritten"
            r" and never removed by you[^.]*\.",
            send,
        )
        assert asked
        assert re.search(r"(?i)show the analyst the violation[^.]*ask", send)

    def test_the_presentation_marks_the_statement_as_the_analysts(self) -> None:
        assert f"[これまでわかっていること]（{YOUR_VIEW}）{{text}}" in _present()
        assert re.search(r"`analyst_view`[^.]*（あなたの見立て）", unwrap(_present()))


class TestTheResultsAreSplitByTheCodeAndRecommendedByTheAgent:
    """US-2 AC 2."""

    def test_the_list_is_read_from_the_command_and_never_made_by_hand(self) -> None:
        offer = _offer()
        assert WITH_ANSWERS in offer
        assert re.search(r"(?i)never build the list by hand", unwrap(offer))

    def test_the_command_it_shows_splits_the_wide_tree(self, tmp_path: Path) -> None:
        # The keys the step names are the ones the command returns.
        base = tmp_path / ".insight"
        _wide_tree.build(base)
        _wide_tree.add_round_2_events(base)
        listed = tree_io.changes(
            _wide_tree.THEME, answers=_wide_tree.round_2_drafts(base), base_dir=base
        )["uncited_below"][_wide_tree.ROOT]
        offer = _offer()
        for key in ("uncited_below", "shown_before", "last_cited_round"):
            assert f"`{key}`" in offer
        assert "shown_before" in UncitedBelow.model_fields
        by_content = [e for e in listed if not e["shown_before"]]
        assert len(by_content) == _wide_tree.NEW_IN_ROUND_2
        assert len(listed) - len(by_content) == _wide_tree.LISTED_BEFORE

    def test_the_drafts_above_do_not_cite_a_result_from_below_yet(self) -> None:
        assert re.search(
            r"(?i)the draft of the root and of a node with nodes below it does not"
            r" yet cite[^.]*\.",
            _drafts(),
        )

    def test_the_statements_of_the_output_are_never_shown(self) -> None:
        assert re.search(
            r"(?i)`statements`[^.]*not checked[^.]*never show", unwrap(_offer())
        )

    def test_a_new_result_is_recommended_or_not_with_a_reason(self) -> None:
        offer = unwrap(_offer())
        assert re.search(
            r"(?i)`shown_before` is `false`[^.]*recommend[^.]*or not", offer
        )
        # The reason of a result left out of the subject is read on the page (ADR-0078 4).
        assert re.search(
            r"(?i)the reason goes into `left_out` of the proposal and the page shows it",
            offer,
        )

    def test_the_reason_is_never_written_into_a_statement(self) -> None:
        assert re.search(
            r"(?i)never write a reason into a statement \(ADR-0069\)",
            unwrap(_offer()),
        )

    def test_a_result_shown_before_is_not_raised_again(self) -> None:
        offer = _offer()
        assert re.search(
            r"(?i)`shown_before` is `true`: a result shown in an earlier round that no"
            r" answer took\. It is not raised again unless a result of this round"
            r" changes what it means",
            unwrap(offer),
        )

    def test_the_block_never_says_cite_event_or_node_below(self) -> None:
        shown = _shown(_offer())
        for inner in ("引用", "出来事", "下の論点", "推奨"):
            assert inner not in shown


class TestAResultShownBeforeCanBeRaised:
    """US-2 AC 3."""

    def test_it_is_raised_only_when_a_result_of_this_round_changes_it(self) -> None:
        raised = re.search(
            r"(?i)raise a result shown before[^.]*only when a result of this round"
            r" changes what it means[^.]*\.",
            unwrap(_offer()),
        )
        assert raised


class TestAnAnswerRestsOnlyOnWhatTheAnalystConfirmed:
    """US-2 AC 4."""

    def test_the_agent_waits_for_the_reply(self) -> None:
        assert re.search(r"(?i)wait for the reply", unwrap(_offer()))


class TestThePresentationSplitsTheLeftOutResultsTheSameWay:
    """The chat after writing splits as the question did (the same `shown_before`)."""

    def test_a_result_shown_before_is_a_count_after_writing_too(self) -> None:
        present = _present()
        assert f"── {SHOWN_BEFORE} ──" in present
        assert re.search(r"(?i)`shown_before` is `true`[^.]*count", unwrap(present))

    def test_the_count_after_writing_is_the_one_the_question_showed(
        self, tmp_path: Path
    ) -> None:
        base = tmp_path / ".insight"
        _wide_tree.build_through_round_2(base)
        left = tree_io.changes(_wide_tree.THEME, base_dir=base)["uncited_below"][
            _wide_tree.ROOT
        ]
        before = [e for e in left if e["shown_before"]]
        assert len(before) == _wide_tree.LISTED_BEFORE
        assert len(left) - len(before) == (
            _wide_tree.NEW_IN_ROUND_2 - _wide_tree.CHOSEN
        )

    def test_the_reference_lists_the_command_with_the_answers(self) -> None:
        reference = reflection_section("## tree_io / tree_check Reference")
        assert table_row(
            reference, "`tree_io changes --theme T --with-answers` (stdin JSON)"
        )[1]


class TestTheWalkCountsTheViewInsideTheGateOfTheReflection:
    def test_the_gate_row_names_the_one_reply_of_t3(self) -> None:
        """Epic 38 US-9 AC 3: the view is read back inside the gate of T3."""
        row = gate_row("theme reflection")
        assert "(`/analysis-reflection {theme_id}` T3)" in row[1]
        assert "the analyst's view" in row[1]

    def test_the_row_copies_nothing_of_what_the_step_asks(self) -> None:
        assert gate_row("theme reflection")[2] == "—"

    def test_all_that_the_step_asks_is_one_gate_and_the_driver_adds_none(
        self,
    ) -> None:
        item = round_item("theme reflection")
        assert re.search(
            r"(?i)everything T3 asks before it writes the answers belongs to that one"
            r" gate, however many replies it takes",
            item,
        )
        assert re.search(r"(?i)the driver adds no question of its own", item)
        for copied in ("見立て", "勧め"):
            assert copied not in item


class TestTheEdgesTheReviewFound:
    """Paths an agent would have had to guess (review of Story 36.3)."""

    def test_a_node_without_a_statement_yet_is_left_out_of_the_file(
        self, tmp_path: Path
    ) -> None:
        assert re.search(
            r"(?i)leave out of the file a node whose draft has no statement yet",
            unwrap(_offer()),
        )
        # The command lists the results below a node the file leaves out.
        base = tmp_path / ".insight"
        _wide_tree.build(base)
        _wide_tree.add_round_2_events(base)
        below = [
            a
            for a in _wide_tree.round_2_drafts(base)
            if a["node_id"] != _wide_tree.ROOT
        ]
        listed = tree_io.changes(_wide_tree.THEME, answers=below, base_dir=base)[
            "uncited_below"
        ][_wide_tree.ROOT]
        assert sum(not e["shown_before"] for e in listed) == _wide_tree.NEW_IN_ROUND_2

    def test_the_command_says_when_it_could_not_read_the_file(self) -> None:
        assert re.search(
            r"(?i)exit code 1[^.]*nothing is listed[^.]*stderr", unwrap(_offer())
        )

    def test_a_kept_statement_keeps_the_results_it_already_cites(self) -> None:
        assert re.search(
            r"(?i)does not yet cite[^.]*that its current answer does not cite",
            _drafts(),
        )

    def test_an_earlier_view_stays_beside_a_new_one(
        self,
    ) -> None:
        assert re.search(
            # Story 38.8: the analyst may take it out on the screen, and nobody else.
            r"(?i)a view of an earlier round stays beside the new one, unless the reply"
            r" takes it out",
            unwrap(_view()),
        )

    def test_an_earlier_view_that_needs_asking_keeps_the_question(self) -> None:
        assert re.search(
            r"(?i)a statement with `analyst_view` that Step T2 says to ask about is"
            r" asked about first, before the proposal is written",
            unwrap(_offer()),
        )

    def test_the_view_shows_the_results_it_rests_on_before_it_is_written(
        self,
    ) -> None:
        assert "  根拠にする分析結果\n    1. {content}（{design_id}）" in _view()

    def test_no_sentence_for_the_analyst_says_read_for_the_view(self) -> None:
        # 読む is kept for reading the analysis note (docs/UBIQUITOUS_LANGUAGE.md).
        # 読者 names who the answer is told to, so it is not that verb.
        assert "読" not in _shown(_offer()).replace("読者", "")
