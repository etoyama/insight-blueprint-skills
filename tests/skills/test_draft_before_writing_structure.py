"""Structure tests: the theme reflection checks the draft and shows it before writing.

Epic 37, Story 37.3 (US-1 AC 1 to AC 5). The question before the answers are written
lists, node by node, the statements this round adds, changes and takes out, read from
the output of ``tree_io answer --dry-run`` and from nowhere else (ADR-0073, ADR-0074,
ADR-0075). A correction is checked the same way and only what it changed is listed
again; the file that passed is the file that is written. The steps live in prose, so
these tests guard the load-bearing parts and run the commands the prose names.
"""

from __future__ import annotations

import re
from pathlib import Path

from ruamel.yaml import YAML

from insight_blueprint.models.tree import AnswerStatement
from skills._shared import tree_check, tree_io
from tests import _wide_tree
from tests.skills._markdown import table_row, unwrap
from tests.skills._reflection import before_writing, reflection_section

VIEW = "#### Before writing: the analyst's view of the subject"
SEND = "#### Send the answers"

DRY_RUN = "tree_io answer --theme {theme_id} --dry-run < {file}"
CHANGE_KEYS = ("first_answer", "kept", "added", "removed", "reworded")
CLOSING = (
    "上に並べた文は、どれも記録と照らす検査を通っています。"
    "この文で、答えを書いてよいですか。",
    "外す番号、足す番号、見立ての言い直し、文の直し、前の答えの文の扱いがあれば、"
    "あわせて書いてください。",
    "直しがあれば、直した文を検査して、変わる所だけをもう一度並べます。",
)


def _offer() -> str:
    return before_writing()


def _send() -> str:
    return unwrap(reflection_section(SEND))


def _present() -> str:
    return unwrap(reflection_section("### Step T5: "))


def _shown(prose: str) -> str:
    """Every Japanese run of a section, joined without spaces: what the analyst reads."""
    return "".join(re.findall(r"[぀-ヿ一-鿿「」、。（）・]+", prose))


def _round_2(tmp_path: Path) -> tuple[Path, list[dict]]:
    base = tmp_path / ".insight"
    _wide_tree.build(base)
    new_events = _wide_tree.add_round_2_events(base)
    return base, _wide_tree.round_2_answers(base, new_events)


def _with_a_number_no_record_holds(answers: list[dict]) -> list[dict]:
    first, *rest = answers
    spoiled = {**first["statements"][0], "text": "記録に無い 987 を足した文"}
    return [{**first, "statements": [spoiled, *first["statements"][1:]]}, *rest]


class TestTheChangingStatementsAreShownBeforeTheyAreWritten:
    """US-1 AC 1."""

    def test_a_node_of_any_depth_goes_into_the_proposal(self) -> None:
        offer = _offer()
        # The page folds the nodes below the subject and opens them (ADR-0078 3); none
        # is left out of what the analyst can read before the answers are written.
        assert re.search(
            r"(?i)every node of `statement_changes` goes into the proposal, whatever its"
            r" depth, a node without nodes below it included",
            unwrap(offer),
        )

    def test_the_order_of_the_cites_alone_makes_two_statements_differ(self) -> None:
        # Why the line needs words: the command calls such a pair reworded, as
        # `tree_io answer` calls the answer changed.
        a, b = "GYM-H01-E01", "GYM-H01-E03"
        before = AnswerStatement(kind="claim", text="同じ文", cites=[a, b])
        after = AnswerStatement(kind="claim", text="同じ文", cites=[b, a])
        assert before != after

    def test_a_recommended_result_enters_the_draft_where_its_reason_puts_it(
        self,
    ) -> None:
        # The walk of an agent that did not write the step (G4, F12a): it had to guess
        # whether a result recommended for the subject goes under the view.
        assert re.search(
            r"(?i)a recommended result that bears out a claim goes into its `cites`;"
            r" one that limits it or leaves it open gets a statement of its own",
            unwrap(_offer()),
        )

    def test_a_round_that_changes_a_statement_is_asked_even_with_no_result_to_offer(
        self,
    ) -> None:
        asked = unwrap(_offer())
        assert "(`statement_changes` is empty), show no screen" in asked
        assert (
            "The question is skipped only then: a round that changes a statement "
            "is asked, even with no result to recommend." in asked
        )


class TestWhatIsShownPassedTheCheckAndIsWhatIsWritten:
    """US-1 AC 2."""

    def test_the_draft_is_checked_by_the_command_that_writes_nothing(self) -> None:
        offer = _offer()
        assert DRY_RUN in offer
        assert re.search(r"(?i)writes nothing", unwrap(offer))

    def test_a_statement_is_shown_only_from_the_output_and_only_when_it_passed(
        self,
    ) -> None:
        offer = unwrap(_offer())
        assert re.search(
            r"(?i)the analyst reads a statement of a draft only on the page, from the"
            r" proposal, and the proposal is written only from drafts for which"
            r" `statement_changes` is not `null`",
            offer,
        )
        assert re.search(r"(?i)never write a statement of a draft into the chat", offer)

    def test_the_keys_the_step_names_are_the_ones_the_command_returns(
        self, tmp_path: Path
    ) -> None:
        base, answers = _round_2(tmp_path)
        checked = tree_io.check_draft(_wide_tree.THEME, answers=answers, base_dir=base)
        offer = _offer()
        assert checked["violations"] == []
        for change in checked["statement_changes"]:
            assert set(CHANGE_KEYS) <= set(change)
        for key in ("statement_changes", "before", "after", *CHANGE_KEYS):
            assert f"`{key}`" in offer

    def test_a_draft_with_a_violation_gives_nothing_to_show(
        self, tmp_path: Path
    ) -> None:
        base, answers = _round_2(tmp_path)
        checked = tree_io.check_draft(
            _wide_tree.THEME,
            answers=_with_a_number_no_record_holds(answers),
            base_dir=base,
        )
        assert checked["violations"]
        assert checked["statement_changes"] is None
        assert re.search(
            r"(?i)exit code 3[^.]*`statement_changes` is `null`", unwrap(_offer())
        )

    def test_what_is_written_is_built_from_the_proposal_that_passed(self) -> None:
        send = _send()
        assert re.search(
            r"(?i)`tree_io` builds the answer to the subject from the proposal and the"
            r" choices",
            send,
        )
        assert re.search(
            r"(?i)never write[^:]*the proposal with the Write or Edit tool", send
        )

    def test_what_the_command_showed_is_what_the_tree_then_holds(
        self, tmp_path: Path
    ) -> None:
        base, answers = _round_2(tmp_path)
        checked = tree_io.check_draft(_wide_tree.THEME, answers=answers, base_dir=base)
        written = tree_io.answer(_wide_tree.THEME, answers=answers, base_dir=base)
        assert written["written"] == checked["written"]
        nodes = {
            n["id"]: n
            for n in tree_io.load_tree(_wide_tree.THEME, base_dir=base)["nodes"]
        }
        for draft in answers:
            assert nodes[draft["node_id"]]["answers"][-1]["statements"] == [
                {k: v for k, v in s.items() if v is not None}
                for s in draft["statements"]
            ]
        for change in checked["statement_changes"]:
            now = nodes[change["node_id"]]["answers"][-1]["statements"]
            assert change["kept"] + len(change["added"]) + len(
                change["reworded"]
            ) == len(now)
            for gone in change["removed"]:
                assert gone not in now

    def test_the_statements_of_the_list_command_are_still_never_shown(self) -> None:
        assert re.search(
            r"(?i)`statements`[^.]*not checked[^.]*never show", unwrap(_offer())
        )


class TestACorrectionIsCheckedAndOnlyWhatItChangedIsShownAgain:
    """US-1 AC 3."""

    def test_a_reply_that_changes_the_draft_is_checked_again(self) -> None:
        assert re.search(
            r"(?i)when the analyst corrects the wording of a sentence instead of"
            r" choosing, change the drafts, check them, run `tree_io propose` and"
            r" `tree_io render` again, say which sentences changed",
            unwrap(_offer()),
        )

    def test_an_answer_written_again_after_the_tree_check_goes_through_the_question(
        self,
    ) -> None:
        assert re.search(
            r"(?i)write a new answer for that node \(Steps T2 and T3\)",
            unwrap(reflection_section("### Step T4: ")),
        )

    def test_a_node_left_with_no_statement_gets_no_answer(self) -> None:
        assert re.search(
            r"(?i)when every statement of a node is removed or leaves the draft,"
            r" send no answer for that node",
            unwrap(_offer()),
        )


class TestACorrectionBeforeWritingAddsNoRound:
    """US-1 AC 4."""

    def test_the_step_says_the_check_adds_no_round(self) -> None:
        assert re.search(
            r"(?i)however many times the draft is checked[^.]*adds no round",
            unwrap(_offer()),
        )

    def test_checking_twice_and_writing_once_adds_one_round(
        self, tmp_path: Path
    ) -> None:
        base, answers = _round_2(tmp_path)
        before = tree_io.check_draft(
            _wide_tree.THEME,
            answers=_with_a_number_no_record_holds(answers),
            base_dir=base,
        )["round"]
        again = tree_io.check_draft(_wide_tree.THEME, answers=answers, base_dir=base)
        written = tree_io.answer(_wide_tree.THEME, answers=answers, base_dir=base)
        assert again["round"] == before
        assert written["round"] == before + 1


def _drop_event(base: Path, design_id: str, event_id: str) -> None:
    """Take an event out of a journal by hand, as a record that changed after an answer."""
    journal = base / "designs" / f"{design_id}_journal.yaml"
    yaml = YAML()
    held = yaml.load(journal)
    held["events"] = [e for e in held["events"] if e["id"] != event_id]
    yaml.dump(held, journal)


class TestAnAnswerTheRecordNoLongerBearsIsWrittenAgainInTheSameRound:
    """US-1 AC 4: the check before the drafts keeps the reflection to one round."""

    def _load(self) -> str:
        return unwrap(reflection_section("### Step T1: "))

    def test_the_tree_is_checked_before_any_draft(self) -> None:
        load = reflection_section("### Step T1: ")
        assert "`tree_check --theme {theme_id}`" in load
        assert re.search(
            r"(?i)`tree_check --theme \{theme_id\}`.{0,160}writes nothing", self._load()
        )

    def test_a_reported_node_gets_its_draft_in_this_round(self) -> None:
        assert re.search(
            r"(?i)exit code 1[^.]*no longer agrees with the record[^.]*\. Give each such"
            r" node a draft in Step T2[^.]*written by the one `tree_io answer` of this"
            r" reflection",
            self._load(),
        )

    def test_the_check_comes_before_the_round_may_skip_the_drafts(self) -> None:
        # Review: with every design stopped the round skipped to Step T6 unchecked.
        load = reflection_section("### Step T1: ")
        assert load.index("`tree_check --theme {theme_id}`") < load.index(
            "skip Steps T2 to T5"
        )
        assert re.search(
            r"(?i)when they stay and the check reported no node, write no answer",
            self._load(),
        )

    def test_a_reported_node_with_no_event_left_to_cite_is_left_as_stale(
        self,
    ) -> None:
        # Gate of Epic 37 (F4): the rule of Step T4, said where the node is first met.
        assert re.search(
            r"(?i)when a reported node has no event left to cite, leave it: an answer"
            r" cannot be withdrawn[^.]*\. List it under \"Stale answers\" in Step T5 with"
            r" its violations and show its answer nowhere",
            self._load(),
        )

    def test_a_check_that_could_not_run_stops_before_any_draft(self) -> None:
        assert re.search(r"(?i)exit code 2[^.]*could not run[^.]*stop", self._load())

    def test_the_check_after_writing_stays_for_what_is_still_wrong(self) -> None:
        check = unwrap(reflection_section("### Step T4: "))
        assert re.search(
            r"(?i)exit code 1[^.]*the current answer of some node violates", check
        )

    def _with_a_stale_answer(self, tmp_path: Path) -> tuple[Path, list[dict], dict]:
        """Round 2 about to be drafted, after a cited event left the record of GYM-Q02."""
        base = tmp_path / ".insight"
        _wide_tree.build(base)
        new_events = _wide_tree.add_round_2_events(base)
        answers = _wide_tree.round_2_answers(base, new_events)
        _drop_event(base, "GYM-H01", "GYM-H01-E02")
        (reported,) = tree_check.check_theme(_wide_tree.THEME, base)
        assert (reported.node_id, reported.round) == ("GYM-Q02", 1)
        # Step T1: the draft of the reported node puts the reported statement right.
        put_right = {
            "node_id": "GYM-Q02",
            "statements": [
                s
                for a in answers
                if a["node_id"] == "GYM-Q02"
                for s in a["statements"]
                if "GYM-H01-E02" not in s["cites"]
            ],
        }
        others = [a for a in answers if a["node_id"] != "GYM-Q02"]
        return base, others, put_right

    def test_fixing_it_with_the_other_answers_adds_one_round(
        self, tmp_path: Path
    ) -> None:
        base, others, put_right = self._with_a_stale_answer(tmp_path)
        answers = [put_right, *others]
        checked = tree_io.check_draft(_wide_tree.THEME, answers=answers, base_dir=base)
        (fixed,) = [
            c for c in checked["statement_changes"] if c["node_id"] == "GYM-Q02"
        ]
        assert [s["cites"] for s in fixed["removed"]] == [["GYM-H01-E02"]]

        written = tree_io.answer(_wide_tree.THEME, answers=answers, base_dir=base)

        assert written["round"] == 2
        assert tree_check.check_theme(_wide_tree.THEME, base) == []

    def test_leaving_it_out_of_the_drafts_leaves_it_for_the_check_after_writing(
        self, tmp_path: Path
    ) -> None:
        # What Step T4 still handles: the draft passes, the earlier answer stays wrong.
        base, others, _ = self._with_a_stale_answer(tmp_path)
        assert (
            tree_io.check_draft(_wide_tree.THEME, answers=others, base_dir=base)[
                "violations"
            ]
            == []
        )

        tree_io.answer(_wide_tree.THEME, answers=others, base_dir=base)

        assert [v.node_id for v in tree_check.check_theme(_wide_tree.THEME, base)] == [
            "GYM-Q02"
        ]


class TestThePresentationAfterWritingShowsTheWrittenAnswer:
    """US-1 AC 5."""

    def test_a_changed_node_shows_its_answer_and_not_the_one_before(self) -> None:
        assert re.search(
            r"(?i)for a changed node, show the answer as it is written[^.]*never"
            r"[^.]*before and after[^.]*again",
            _present(),
        )

    def test_every_written_answer_is_shown_in_full_and_none_as_a_count(self) -> None:
        # Real data of Epic 37 (F15): the answers of the leaves were given as
        # 「確認した下書きのまま書いた（9文・9文・6文）」, with no sentence of them.
        present = _present()
        assert re.search(
            r"(?i)show the answer of every node in full, statement by statement, also"
            r" of a node whose draft the analyst read in Step T3",
            present,
        )
        assert re.search(
            r"(?i)never give an answer as a count of its statements, or as the draft"
            r" the analyst took",
            present,
        )

    def test_after_writing_no_answer_is_shown_before_the_tree_check(self) -> None:
        check = unwrap(reflection_section("### Step T4: "))
        assert re.search(
            r"(?i)once the answers are written, show no answer to the analyst before"
            r" `tree_check` has run",
            check,
        )
        assert re.search(
            r"(?i)the proposal[^.]*passed the same check[^.]*ADR-0073", check
        )


class TestTheViewIsCheckedOnTheResultsItIsShownWith:
    """Epic 37, US-2 AC 2."""

    def test_a_view_that_breaks_the_check_is_asked_before_the_proposal_is_written(
        self,
    ) -> None:
        assert re.search(
            r"(?i)a statement with `analyst_view` that breaks the check is asked about"
            r" before the proposal is written[^.]*never rewrite or remove it",
            unwrap(_offer()),
        )

    def test_what_the_analyst_says_of_a_view_that_violates_goes_into_the_draft(
        self,
    ) -> None:
        # Gate of Epic 37 (F2): 「Send what the analyst says」 read as "run tree_io answer".
        offer = unwrap(_offer())
        assert re.search(
            r"(?i)put what the analyst says into the draft, exactly as they say it and"
            r" with the mark, and run `tree_io answer --dry-run` again",
            offer,
        )

    def test_asking_about_a_view_that_violates_writes_nothing(self) -> None:
        offer = unwrap(_offer())
        assert re.search(
            r"(?i)asking this ends no question and writes nothing[^.]*the answers are"
            r" written only by the confirmation",
            offer,
        )
        (asked,) = re.findall(
            r"(?i)a statement with `analyst_view` that violates is never rewritten.*?"
            r"Removed statements in Step T5\.",
            offer,
        )
        assert "tree_io answer --dry-run" in asked
        assert not re.search(r"(?i)\bsend what\b", asked)

    def test_a_view_said_again_or_on_other_results_is_checked_again(self) -> None:
        assert re.search(
            r"(?i)when the analyst says the view again or changes the results it"
            r" rests on[^.]*checked again",
            unwrap(_offer()),
        )

    def test_the_view_on_recommended_results_passes_and_is_listed(
        self, tmp_path: Path
    ) -> None:
        base, answers = _round_2(tmp_path)
        checked = tree_io.check_draft(_wide_tree.THEME, answers=answers, base_dir=base)
        (root,) = [
            c for c in checked["statement_changes"] if c["node_id"] == _wide_tree.ROOT
        ]
        views = [s for s in root["added"] if s.get("analyst_view")]
        assert [s["text"] for s in views] == [_wide_tree.ANALYST_VIEW]

    def test_a_view_with_a_number_no_result_holds_stops_the_draft(
        self, tmp_path: Path
    ) -> None:
        base, answers = _round_2(tmp_path)
        *below, root = answers
        assert root["node_id"] == _wide_tree.ROOT
        spoiled = [
            {**s, "text": s["text"] + "。987人に効く"} if s.get("analyst_view") else s
            for s in root["statements"]
        ]
        checked = tree_io.check_draft(
            _wide_tree.THEME,
            answers=[*below, {**root, "statements": spoiled}],
            base_dir=base,
        )
        assert {v["node_id"] for v in checked["violations"]} == {_wide_tree.ROOT}
        assert checked["statement_changes"] is None


class TestTheReferenceListsTheCommandThatChecksWithoutWriting:
    def test_the_row_stands_in_the_table_of_commands(self) -> None:
        reference = reflection_section("## tree_io / tree_check Reference")
        row = table_row(reference, "`tree_io answer --theme T --dry-run` (stdin JSON)")
        assert re.search(r"(?i)writes nothing", row[1])
        assert "`statement_changes`" in row[1]
