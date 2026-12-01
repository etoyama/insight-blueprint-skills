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
from typing import get_args

from ruamel.yaml import YAML

from insight_blueprint.models.tree import AnswerStatement
from skills._shared import tree_check, tree_io
from skills._shared.tree_changes import ChangedPart
from tests import _wide_tree
from tests.skills._markdown import table_row, table_rows, unwrap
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

    def test_the_draft_is_a_part_of_the_one_question(self) -> None:
        parts = re.findall(r"^\d\. \*\*([^*]+)\*\*", _offer(), re.MULTILINE)
        assert parts.index("Overstated") < parts.index("The draft")
        assert parts.index("The draft") < parts.index("The question")

    def test_a_statement_is_listed_as_added_changed_or_taken_out(self) -> None:
        offer = _offer()
        for line in (
            "  足す  [",
            "  変える [",
            "  外す  [",
            "     前: 「",
            "     後: 「",
        ):
            assert line in offer
        assert "主題の答えはこう変わる" in offer
        assert "この論点の答えはこう変わる" in offer

    def test_the_statements_that_stay_are_a_count(self) -> None:
        offer = _offer()
        assert "変えない文: {N}つ" in offer
        assert re.search(
            r"(?i)`kept`[^.]*count[^.]*never[^.]*written out", unwrap(offer)
        )

    def test_a_node_of_any_depth_is_listed_and_none_is_folded(self) -> None:
        offer = _offer()
        assert (
            "── 下に論点を持たない論点の答え（自分の分析の新しい結果から書く） ──"
            in offer
        )
        assert re.search(
            r"(?i)every node of `statement_changes` is listed, whatever its depth: never"
            r" fold[^.]*a node without nodes below it included",
            unwrap(offer),
        )

    def test_a_pair_says_what_differs_by_the_values_the_command_gives(self) -> None:
        # Gate of Epic 37 (F10): the step once told the kind, the mark and the order of
        # the cites by comparing 前 and 後 itself, a condition no output held (ADR-0072).
        offer = _offer()
        assert re.search(
            r"(?i)a pair says what differs by the values of its `changed`, copied into"
            r" words, never by comparing `before` and `after` yourself",
            unwrap(offer),
        )
        table = offer[offer.index("| In `changed` | On the line |") :].split("\n\n")[0]
        named = {
            value
            for first, *_ in table_rows(table)[2:]
            for value in re.findall(r"`([a-z_]+)`", first)
        }
        assert named == set(get_args(ChangedPart))

    def test_each_value_has_its_words(self) -> None:
        offer = _offer()
        assert "[{前の種類} → {後の種類}]" in table_row(offer, "`kind`")[1]
        assert "without it the one kind" in table_row(offer, "`kind`")[1]
        views = table_row(offer, "`analyst_view_added`, `analyst_view_removed`")[1]
        assert "（分析者の見立てにした）" in views
        assert "（分析者の見立てから外した）" in views
        strength = table_row(
            offer, "`strength_added`, `strength_removed`, `strength_changed`"
        )[1]
        assert "（どこまで言い切るか: {前} → {後}）" in strength
        assert "言える" in strength and "示唆まで" in strength
        assert "選んでいない" in strength
        cites = table_row(offer, "`cites`")[1]
        assert "を足す" in cites and "を外す" in cites
        assert (
            "（根拠の並び順だけが変わる）" in table_row(offer, "`cite_order` alone")[1]
        )
        assert "written once" in table_row(offer, "`text`")[1]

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
            r"(?i)a recommended result that bears out the view goes into the `cites` of"
            r" the view; one that limits it or leaves it open gets a statement of its"
            r" own",
            unwrap(_offer()),
        )

    def test_the_block_of_another_node_shows_what_was_not_recommended(self) -> None:
        # G4, F12b: the template had no such line and the agent made one up.
        assert (
            "勧めなかった、この回の分析結果: 3（{a few words of its content}）、5（{…}）"
            "— {why not}" in _offer()
        )

    def test_a_changed_statement_says_what_it_newly_rests_on_with_wo_tasu(self) -> None:
        # G4, F12c: 「を足す」 was written for a number only.
        offer = _offer()
        assert "← この論点の分析の新しい結果を足す" in offer
        assert re.search(
            r"(?i)a changed statement takes を足す after either, an added one takes"
            r" neither",
            unwrap(offer),
        )

    def test_a_first_answer_says_so(self) -> None:
        offer = _offer()
        assert "（初めての答え）" in offer
        assert re.search(
            r"(?i)`first_answer` is `true` shows （初めての答え）", unwrap(offer)
        )

    def test_a_round_that_changes_a_statement_is_asked_even_with_no_result_to_offer(
        self,
    ) -> None:
        skipped = re.search(
            r"(?i)skip the question[^.]*only when([^.]*)\.", unwrap(_offer())
        )
        assert skipped
        assert re.search(r"(?i)`statement_changes` is empty", skipped.group(1))

    def test_the_closing_question_asks_about_the_sentences_shown(self) -> None:
        shown = _shown(_offer())
        for sentence in CLOSING:
            assert sentence in shown

    def test_the_mark_of_a_statement_names_the_recommended_result_by_its_number(
        self,
    ) -> None:
        offer = _offer()
        assert "← {4} を足す" in offer
        assert "← この論点の分析の新しい結果" in offer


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
            r"(?i)show a statement of a draft only from `statement_changes`"
            r"[^.]*only when it is not `null`",
            offer,
        )
        assert re.search(r"(?i)never build the lines by hand", offer)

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

    def test_the_file_that_passed_is_the_file_that_is_sent(self) -> None:
        assert re.search(
            r"(?i)send the file that passed[^.]*as it is[^.]*never edit it",
            _send(),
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

    def test_the_first_question_shows_no_draft_because_none_is_checked_yet(
        self,
    ) -> None:
        view = unwrap(reflection_section(VIEW))
        assert re.search(
            r"(?i)sees no statement of a draft here[^.]*not checked yet[^.]*ADR-0073",
            view,
        )

    def test_a_removed_statement_is_said_in_the_same_question(self) -> None:
        offer = _offer()
        assert "記録と照らす検査に通らず、書かない文（{N}件）" in offer
        assert re.search(
            r"(?i)\*\*Removed\*\*[^.]*removed from the draft[^.]*violation",
            unwrap(offer),
        )


class TestACorrectionIsCheckedAndOnlyWhatItChangedIsShownAgain:
    """US-1 AC 3."""

    def test_a_reply_that_changes_the_draft_is_checked_again(self) -> None:
        assert re.search(
            r"(?i)when the reply changes the draft[^.]*run `tree_io answer --dry-run`"
            r" again",
            unwrap(_offer()),
        )

    def test_only_what_the_correction_changed_is_listed(self) -> None:
        offer = _offer()
        assert "直した所（記録と照らす検査は通っている）" in offer
        assert "ほかの文は、前に並べたとおり。" in offer
        assert re.search(
            r"(?i)list only the lines that differ from the ones shown before",
            unwrap(offer),
        )

    def test_a_line_that_is_gone_says_what_is_no_longer_done(self) -> None:
        # The human reading: 変えない read like the count 変えない文, with another meaning.
        offer = _offer()
        for head in ("足すのをやめる", "言い直しをやめる", "外すのをやめる"):
            assert head in offer
        assert "  足すのをやめる [注意すべきこと] 「{text}」（{3} を外した）" in offer
        assert re.search(
            r"(?i)言い直しをやめる[^.]*with the sentence that stays", unwrap(offer)
        )

    def test_a_number_named_in_another_block_carries_a_few_words_of_its_content(
        self,
    ) -> None:
        # The human reading: 「勧める分析結果: 8」 sent the reader up to find what 8 was.
        offer = _offer()
        assert (
            "根拠に入れることを勧める分析結果: 2（{a few words of its content}）、4（{…}）"
            in offer
        )
        assert re.search(
            r"(?i)block of another node names it by that number,? with a few words of"
            r" its content in brackets",
            unwrap(offer),
        )

    def test_a_changed_pair_takes_the_place_of_the_one_shown(self) -> None:
        # Else a corrected 後 shows twice: once as 変える and once as 変えない.
        assert re.search(
            r"(?i)a line about a statement shown before takes the place of its line",
            unwrap(_offer()),
        )

    def test_a_statement_removed_while_correcting_is_said_there(self) -> None:
        assert re.search(
            r"(?i)直した所:[^.]*a statement removed in this check as 書かない文 and under"
            r" no other head",
            unwrap(_offer()),
        )

    def test_an_answer_written_again_after_the_tree_check_is_shown_first(self) -> None:
        assert re.search(
            r"(?i)come back to this step from Step T4[^.]*check the new draft"
            r"[^.]*show it under 直した所 before it is sent",
            unwrap(_offer()),
        )

    def test_a_node_left_with_no_statement_gets_no_answer(self) -> None:
        assert re.search(
            r"(?i)when every statement of a node is removed or leaves the draft,"
            r" send no answer for that node",
            unwrap(_offer()),
        )

    def test_the_same_question_goes_on_with_its_short_form(self) -> None:
        offer = _offer()
        assert "「この文で、答えを書いてよいですか。」" in offer
        assert re.search(r"(?i)直した所[^.]*the same question going on", unwrap(offer))

    def test_the_answers_are_sent_only_after_the_analyst_takes_the_draft(
        self,
    ) -> None:
        assert re.search(
            r"(?i)send the answers only after the analyst takes the draft"
            r" as it was last shown",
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

    def test_the_line_of_such_a_statement_says_why_it_goes(self) -> None:
        assert "（記録と合わなくなった）" in before_writing()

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
        assert re.search(r"(?i)the draft[^.]*passed the same check[^.]*ADR-0073", check)


class TestTheViewIsCheckedOnTheResultsItIsShownWith:
    """Epic 37, US-2 AC 2."""

    def test_the_view_enters_the_check_with_the_results_its_line_names(self) -> None:
        assert re.search(
            r"(?i)give the view the `cites` its line 根拠 names", unwrap(_offer())
        )

    def test_a_view_that_breaks_the_check_is_asked_before_the_question_is_shown(
        self,
    ) -> None:
        assert re.search(
            r"(?i)a view that breaks the check is asked about before the question is"
            r" shown[^.]*never rewrite or remove it",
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
            r" sent only once the analyst took the draft as it was last shown",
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
