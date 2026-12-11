"""Tests for tree_check, the read-only check of cited answers (Epic 18, Story 18.3).

The check exists to stop #105: a number in an answer that no journal record holds.
Synthetic data only (public-library holds, theme LIB).
"""

from __future__ import annotations

import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from insight_blueprint.models.delegation import JudgmentReason
from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.tree import QuestionTree
from skills._shared import design_journal, tree_check
from skills._shared._atomic import atomic_write_yaml
from skills._shared.tree_check import (
    DecisionViolation,
    ReasonViolation,
    Violation,
    find_violations,
    numbers_in,
)


def values(text: str) -> list[Decimal]:
    return [n.value for n in numbers_in(text)]


def signs(text: str) -> list[str]:
    return [n.sign for n in numbers_in(text)]


class TestNumbersIn:
    def test_a_text_without_digits_has_no_numbers(self) -> None:
        assert numbers_in("取消を除いて比べた") == []

    def test_a_number_keeps_the_token_as_written_and_its_value(self) -> None:
        (found,) = numbers_in("およそ1.90倍")
        assert (found.token, found.value) == ("1.90", Decimal("1.9"))

    def test_numbers_come_in_order_of_appearance(self) -> None:
        assert values("152件と80件") == [Decimal(152), Decimal(80)]

    def test_full_width_forms_equal_the_ascii_forms(self) -> None:
        assert values("３４．６％") == values("34.6%") == [Decimal("34.6")]

    def test_the_token_is_kept_after_normalization(self) -> None:
        assert [n.token for n in numbers_in("１，２３４．５")] == ["1,234.5"]

    def test_a_thousands_separator_is_removed(self) -> None:
        assert values("1,234件") == [Decimal(1234)]

    def test_a_comma_that_is_not_a_thousands_separator_splits_the_number(self) -> None:
        assert values("12,5") == [Decimal(12), Decimal(5)]

    def test_values_compare_by_value_not_by_spelling(self) -> None:
        assert values("1.90") == values("1.9")
        assert values("01") == values("1")

    @pytest.mark.parametrize(
        "text", ["34.6%", "34.6％", "34.6 %", "34.6パーセント", "34.6件"]
    )
    def test_the_unit_is_ignored(self, text: str) -> None:
        assert values(text) == [Decimal("34.6")]

    def test_a_converted_value_is_a_different_number(self) -> None:
        assert values("0.346") != values("34.6")

    def test_a_rounded_value_is_a_different_number(self) -> None:
        assert values("35") != values("34.6")

    @pytest.mark.parametrize(
        "text",
        [
            "-3.2",
            "−3.2",
            "－3.2",
            "‐3.2",
            "–3.2",
            "—3.2",
            "▲3.2",
            "△3.2",
            "▼3.2",
            "▽3.2",
        ],
    )
    def test_a_clear_minus_sign_belongs_to_the_number(self, text: str) -> None:
        (found,) = numbers_in(text)
        assert (found.sign, found.value) == ("-", Decimal("3.2"))

    @pytest.mark.parametrize("text", ["+3.2", "＋3.2"])
    def test_a_clear_plus_sign_belongs_to_the_number(self, text: str) -> None:
        (found,) = numbers_in(text)
        assert (found.sign, found.value) == ("+", Decimal("3.2"))

    def test_a_number_written_without_a_sign_has_none(self) -> None:
        assert signs("3.2ポイント") == [""]

    def test_the_token_keeps_the_sign_as_written(self) -> None:
        assert [n.token for n in numbers_in("前年比▲3.2%")] == ["▲3.2"]

    @pytest.mark.parametrize("text", ["10-20", "10+20", "2026-11-21"])
    def test_a_hyphen_or_plus_right_after_a_digit_is_not_a_sign(
        self, text: str
    ) -> None:
        assert set(signs(text)) == {""}

    @pytest.mark.parametrize("text", ["LIB-H01-E02", "A-3.2", "LIB-3", "Ｑ－3"])
    def test_a_hyphen_right_after_a_letter_of_an_id_is_not_a_sign(
        self, text: str
    ) -> None:
        assert set(signs(text)) == {""}

    def test_a_hyphen_after_a_japanese_word_is_a_sign(self) -> None:
        assert signs("前年比-3.2%") == ["-"]

    @pytest.mark.parametrize(
        ("text", "sign"), [("- 3.2", "-"), ("▲ 3.2", "-"), ("+ 3.2", "+")]
    )
    def test_a_sign_set_apart_by_spaces_still_belongs_to_the_number(
        self, text: str, sign: str
    ) -> None:
        assert signs(text) == [sign]

    def test_a_range_written_with_spaces_reads_as_a_signed_number(self) -> None:
        # Told apart from "10 -20" by nothing a reader could rely on, so it
        # falls on the side of a violation.
        assert signs("10 - 20") == ["", "-"]

    def test_a_wave_dash_is_a_range_never_a_sign(self) -> None:
        assert signs("〜3日") == [""]

    def test_a_number_is_a_whole_token_never_a_substring(self) -> None:
        assert Decimal("1.9") not in values("21.95")
        assert Decimal(5) not in values("152")

    def test_nothing_is_exempt_for_looking_like_an_id_or_a_date(self) -> None:
        assert values("LIB-H01-E02は2026年11月21日") == [
            Decimal(1),
            Decimal(2),
            Decimal(2026),
            Decimal(11),
            Decimal(21),
        ]


ROOT_QUESTION = "取り置き期限を延ばす試行をするか"


def node(node_id: str, parent: str | None = None, **fields: object) -> dict:
    base: dict = {"id": node_id, "question": f"{node_id} の問い"}
    if parent is not None:
        base |= {"parent_question_id": parent, "contribution": "寄与"}
    return base | fields


def answer_of(*statements: dict, round: int = 1) -> dict:
    return {"round": round, "root_revision": 1, "statements": list(statements)}


def claim(text: str, *cites: str) -> dict:
    return {"kind": "claim", "text": text, "cites": list(cites)}


def tree_with(*nodes: dict) -> QuestionTree:
    """LIB-Q01 (root) with LIB-Q02 under it, then whatever *nodes* adds."""
    return QuestionTree.model_validate(
        {
            "theme_id": "LIB",
            "root_revisions": [
                {
                    "revision": 1,
                    "question": ROOT_QUESTION,
                    "aim": {
                        "kind": "business",
                        "decision_maker": "図書館員",
                        "decision": "取り置き期限を延ばす試行を始めるか",
                    },
                }
            ],
            "nodes": [{"id": "LIB-Q01", "question": ROOT_QUESTION}, *nodes],
        }
    )


def checked(statement: dict, events: dict[str, str]) -> list[Violation]:
    """Violations of one answer to LIB-Q02, which links LIB-H01."""
    tree = tree_with(
        node(
            "LIB-Q02", "LIB-Q01", design_ids=["LIB-H01"], answers=[answer_of(statement)]
        )
    )
    return find_violations(tree, events)


class TestFindViolations:
    def test_an_answer_that_only_cites_what_the_journal_holds_is_clean(self) -> None:
        events = {"LIB-H01-E01": "取消を除いた期限切れは34.6%だった"}
        assert checked(claim("期限切れは34.6%だった", "LIB-H01-E01"), events) == []

    def test_a_cite_without_an_event_is_a_missing_event(self) -> None:
        found = checked(claim("取消を除いた", "LIB-H01-E09"), {})
        assert found == [Violation("LIB-Q02", 1, 1, "missing-event", "LIB-H01-E09")]

    def test_a_cite_of_a_design_outside_the_node_is_an_unlinked_design(self) -> None:
        events = {"LIB-H02-E01": "記録"}
        found = checked(claim("記録のとおり", "LIB-H02-E01"), events)
        assert found == [Violation("LIB-Q02", 1, 1, "unlinked-design", "LIB-H02-E01")]

    def test_a_number_that_no_cited_event_holds_is_not_cited(self) -> None:
        events = {"LIB-H01-E01": "期限切れは152件"}
        found = checked(claim("期限切れは153件だった", "LIB-H01-E01"), events)
        assert found == [Violation("LIB-Q02", 1, 1, "number-not-cited", "153")]

    def test_a_number_is_compared_by_value(self) -> None:
        events = {"LIB-H01-E01": "割合は１，２００．０％"}
        assert checked(claim("割合は1200パーセント", "LIB-H01-E01"), events) == []

    def test_a_signed_number_the_record_states_in_words_is_not_cited(self) -> None:
        events = {"LIB-H01-E01": "期限切れは3.2ポイント減った"}
        found = checked(claim("期限切れは−3.2ポイント", "LIB-H01-E01"), events)
        assert [(v.kind, v.text) for v in found] == [("number-not-cited", "−3.2")]

    @pytest.mark.parametrize(
        ("recorded", "written", "token"),
        [
            ("3.2", "△3.2", "△3.2"),
            ("3.2", "- 3.2", "- 3.2"),
            ("A-3.2", "−3.2", "−3.2"),
        ],
    )
    def test_no_spelling_of_a_sign_slips_past_an_unsigned_record(
        self, recorded: str, written: str, token: str
    ) -> None:
        events = {"LIB-H01-E01": f"差は {recorded} ポイント"}
        found = checked(claim(f"差は {written} ポイント", "LIB-H01-E01"), events)
        assert [(v.kind, v.text) for v in found] == [("number-not-cited", token)]

    def test_the_same_sign_in_another_glyph_is_the_same_number(self) -> None:
        events = {"LIB-H01-E01": "前年比 -3.2%"}
        assert checked(claim("前年比▲3.2%", "LIB-H01-E01"), events) == []

    def test_a_recorded_plus_sign_passes_when_written_again(self) -> None:
        events = {"LIB-H01-E01": "前年比 +3.2%"}
        assert checked(claim("前年比+3.2%", "LIB-H01-E01"), events) == []

    @pytest.mark.parametrize(
        ("recorded", "written", "token"),
        [
            ("-3.2", "3.2", "3.2"),
            ("-3.2", "+3.2", "+3.2"),
            ("3.2", "+3.2", "+3.2"),
            ("+3.2", "3.2", "3.2"),
        ],
    )
    def test_a_number_matches_only_with_the_sign_the_record_wrote(
        self, recorded: str, written: str, token: str
    ) -> None:
        events = {"LIB-H01-E01": f"差は {recorded} ポイント"}
        found = checked(claim(f"差は {written} ポイント", "LIB-H01-E01"), events)
        assert [(v.kind, v.text) for v in found] == [("number-not-cited", token)]

    def test_without_any_existing_event_every_number_is_not_cited(self) -> None:
        found = checked(claim("152件だった", "LIB-H01-E09"), {})
        assert [(v.kind, v.text) for v in found] == [
            ("missing-event", "LIB-H01-E09"),
            ("number-not-cited", "152"),
        ]

    def test_a_number_repeated_in_one_statement_is_reported_once(self) -> None:
        events = {"LIB-H01-E01": "記録"}
        found = checked(claim("7件、つまり7.0件", "LIB-H01-E01"), events)
        assert [v.text for v in found] == ["7"]

    def test_a_number_in_a_cite_id_does_not_count_as_cited(self) -> None:
        events = {"LIB-H01-E01": "記録"}
        assert checked(claim("1件", "LIB-H01-E01"), events)[0].text == "1"

    def test_only_the_last_answer_of_a_node_is_checked(self) -> None:
        old = answer_of(claim("999件", "LIB-H01-E09"), round=1)
        new = answer_of(claim("記録のとおり", "LIB-H01-E01"), round=2)
        tree = tree_with(
            node("LIB-Q02", "LIB-Q01", design_ids=["LIB-H01"], answers=[old, new])
        )
        assert find_violations(tree, {"LIB-H01-E01": "記録"}) == []

    def test_the_violation_names_the_round_and_the_statement(self) -> None:
        first = answer_of(claim("記録", "LIB-H01-E01"), round=1)
        second = answer_of(
            claim("記録", "LIB-H01-E01"), claim("9件", "LIB-H01-E01"), round=2
        )
        tree = tree_with(
            node("LIB-Q02", "LIB-Q01", design_ids=["LIB-H01"], answers=[first, second])
        )
        (found,) = find_violations(tree, {"LIB-H01-E01": "記録"})
        assert (found.round, found.statement) == (2, 2)

    def _nested(self, answered: str) -> QuestionTree:
        """Q02 (H01) has the children Q03 (H02) and Q04 (H03); Q03 has Q05 (H04)."""
        answer = answer_of(claim("記録", "LIB-H04-E01"))
        nodes = {
            "LIB-Q02": node("LIB-Q02", "LIB-Q01", design_ids=["LIB-H01"]),
            "LIB-Q03": node("LIB-Q03", "LIB-Q02", design_ids=["LIB-H02"]),
            "LIB-Q04": node("LIB-Q04", "LIB-Q02", design_ids=["LIB-H03"]),
            "LIB-Q05": node("LIB-Q05", "LIB-Q03", design_ids=["LIB-H04"]),
        }
        nodes[answered]["answers"] = [answer]
        return tree_with(*nodes.values())

    def test_a_parent_may_cite_a_design_linked_to_a_grandchild(self) -> None:
        assert find_violations(self._nested("LIB-Q02"), {"LIB-H04-E01": "記録"}) == []

    def test_a_sibling_branch_is_not_a_place_to_cite_from(self) -> None:
        found = find_violations(self._nested("LIB-Q04"), {"LIB-H04-E01": "記録"})
        assert [v.kind for v in found] == ["unlinked-design"]

    def test_a_child_may_not_cite_a_design_linked_only_to_its_parent(self) -> None:
        tree = tree_with(
            node("LIB-Q02", "LIB-Q01", design_ids=["LIB-H01"]),
            node(
                "LIB-Q03",
                "LIB-Q02",
                answers=[answer_of(claim("記録", "LIB-H01-E01"))],
            ),
        )
        found = find_violations(tree, {"LIB-H01-E01": "記録"})
        assert [v.kind for v in found] == ["unlinked-design"]

    def test_violations_are_ordered_by_node_statement_cite_then_number(self) -> None:
        tree = tree_with(
            node(
                "LIB-Q02",
                "LIB-Q01",
                answers=[
                    answer_of(
                        claim("8件と9件", "LIB-H01-E01", "LIB-H02-E01"),
                        claim("5件", "LIB-H01-E01"),
                    )
                ],
            ),
            node(
                "LIB-Q03", "LIB-Q01", answers=[answer_of(claim("記録", "LIB-H01-E02"))]
            ),
        )
        found = find_violations(tree, {"LIB-H02-E01": "記録"})
        assert [(v.node_id, v.statement, v.kind, v.text) for v in found] == [
            ("LIB-Q02", 1, "missing-event", "LIB-H01-E01"),
            ("LIB-Q02", 1, "unlinked-design", "LIB-H01-E01"),
            ("LIB-Q02", 1, "unlinked-design", "LIB-H02-E01"),
            ("LIB-Q02", 1, "number-not-cited", "8"),
            ("LIB-Q02", 1, "number-not-cited", "9"),
            ("LIB-Q02", 2, "missing-event", "LIB-H01-E01"),
            ("LIB-Q02", 2, "unlinked-design", "LIB-H01-E01"),
            ("LIB-Q02", 2, "number-not-cited", "5"),
            ("LIB-Q03", 1, "missing-event", "LIB-H01-E02"),
            ("LIB-Q03", 1, "unlinked-design", "LIB-H01-E02"),
        ]


class TestTheNumberThatWasNeverRecorded:
    """#105: a ratio computed in the answer passed as if the journal held it."""

    EVENTS = {
        "LIB-H01-E01": "期限切れの予約は152件だった",
        "LIB-H01-E02": "取消を除くと80件だった",
    }

    def test_a_ratio_made_from_two_cited_counts_is_stopped(self) -> None:
        text = "期限切れは取消除外後のおよそ1.9倍だった"
        found = checked(claim(text, "LIB-H01-E01", "LIB-H01-E02"), self.EVENTS)
        assert found == [Violation("LIB-Q02", 1, 1, "number-not-cited", "1.9")]

    def test_a_ratio_written_as_a_round_number_is_stopped_too(self) -> None:
        text = "期限切れは取消除外後のおよそ2倍だった"
        found = checked(claim(text, "LIB-H01-E01", "LIB-H01-E02"), self.EVENTS)
        assert [(v.kind, v.text) for v in found] == [("number-not-cited", "2")]

    def test_transcribing_the_recorded_numbers_passes(self) -> None:
        text = "期限切れは152件で、取消を除くと80件だった"
        assert checked(claim(text, "LIB-H01-E01", "LIB-H01-E02"), self.EVENTS) == []

    def test_a_computed_number_passes_once_a_cited_event_records_it(self) -> None:
        events = self.EVENTS | {"LIB-H01-E03": "152 / 80 = 1.9 と計算した"}
        text = "期限切れは取消除外後のおよそ1.9倍だった"
        cites = ("LIB-H01-E01", "LIB-H01-E02", "LIB-H01-E03")
        assert checked(claim(text, *cites), events) == []


class TestIdsAndReflectionRoundsAreNotNumbers:
    """Epic 35, US-6 (ADR-0065): what names a part of the tree is not a result."""

    EVENTS = {"LIB-H01-E01": "期限切れは152件、率比は1.34だった"}

    def found(self, text: str, round: int = 1) -> list[tuple[str, str]]:
        tree = tree_with(
            node(
                "LIB-Q02",
                "LIB-Q01",
                design_ids=["LIB-H01"],
                answers=[answer_of(claim(text, "LIB-H01-E01"), round=round)],
            ),
            node("LIB-Q03", "LIB-Q01", design_ids=["LIB-H02"]),
        )
        return [(v.kind, v.text) for v in find_violations(tree, self.EVENTS)]

    @pytest.mark.parametrize(
        "text",
        [
            "LIB-Q03 と LIB-Q02 は互いを待たない。期限切れは152件だった",
            "LIB-H01 と LIB-H02 の記録では、期限切れは152件だった",
            "LIB-H01-E01 のとおり、期限切れは152件だった",
            "ＬＩＢ－Ｑ０３ のとおり、期限切れは152件だった",
        ],
    )
    def test_an_id_of_a_node_or_a_linked_design_or_its_event_is_not_counted(
        self, text: str
    ) -> None:
        # AC 1: a design linked anywhere in the tree, not only on this branch.
        assert self.found(text) == []

    @pytest.mark.parametrize(
        ("text", "token"),
        [
            ("LIB-Q99 の結果から、期限切れは152件", "99"),
            ("LIB-H07 の結果から、期限切れは152件", "07"),
            ("FRN-Q05 の結果から、期限切れは152件", "05"),
            ("LIB-Q020 の結果から、期限切れは152件", "020"),
        ],
    )
    def test_an_id_the_tree_does_not_hold_is_still_counted(
        self, text: str, token: str
    ) -> None:
        # AC 3: a node not on the tree, a design on no node, another theme.
        assert self.found(text) == [("number-not-cited", token)]

    def test_an_event_id_of_a_design_on_no_node_is_still_counted(self) -> None:
        assert self.found("LIB-H07-E02 では期限切れは152件") == [
            ("number-not-cited", "07"),
            ("number-not-cited", "02"),
        ]

    def test_an_event_id_of_a_linked_design_is_a_name_even_if_not_recorded(
        self,
    ) -> None:
        # The cite, not the text, is what must exist: missing-event checks it.
        assert self.found("LIB-H01-E99 と並べると、期限切れは152件") == []

    def test_a_dash_right_after_an_id_is_a_hyphen_as_before(self) -> None:
        # The id is blanked out with letters, so the rule of _NUMBER still
        # reads a dash right after it as a hyphen, not as a minus.
        assert self.found("LIB-Q03−1.34 を見ると、期限切れは152件") == []

    @pytest.mark.parametrize(
        ("text", "token"),
        [
            ("率比は1.2回目の振り返りで1を超えた", "1.2"),
            ("差は1,002回目の振り返りで", "1,002"),
            ("LIB-Q02.7 倍だった", "02.7"),
            ("LIB-H01-E01.5倍だった", "01.5"),
        ],
    )
    def test_a_number_that_only_ends_in_a_name_is_counted_whole(
        self, text: str, token: str
    ) -> None:
        # A name is left out only when the whole number is the name: the tail
        # of 1.2 is not a round, and the head of 02.7 is not an id.
        assert ("number-not-cited", token) in self.found(text, round=2)

    def test_a_sign_before_an_id_is_not_moved_onto_the_next_number(self) -> None:
        assert self.found("▲LIB-Q02 5%") == [("number-not-cited", "5")]

    def test_a_round_too_long_to_be_an_int_is_still_checked(self) -> None:
        found = self.found("9" * 5000 + "回目の振り返りで")
        assert [kind for kind, _ in found] == ["number-not-cited"]

    def test_a_number_beside_an_id_is_still_counted(self) -> None:
        assert self.found("LIB-Q03 では期限切れが30%増えた") == [
            ("number-not-cited", "30")
        ]

    @pytest.mark.parametrize("n", [1, 2])
    def test_a_reflection_round_up_to_the_current_one_is_not_counted(
        self, n: int
    ) -> None:
        # AC 2: the answer being written is round 2.
        assert self.found(f"{n}回目の振り返りで、期限切れは152件", round=2) == []

    @pytest.mark.parametrize(
        ("text", "token"),
        [
            ("3回目の振り返りで、期限切れは152件", "3"),
            ("0回目の振り返りで、期限切れは152件", "0"),
            ("振り返りの2回目で、期限切れは152件", "2"),
            ("2回目の通知で来館した人は40人だった", "2"),
        ],
    )
    def test_any_other_round_is_still_counted(self, text: str, token: str) -> None:
        # AC 3: a round not yet taken, another wording, another thing counted.
        assert self.found(text, round=2)[0] == ("number-not-cited", token)

    def test_a_value_to_compare_with_is_still_counted(self) -> None:
        # AC 3: the 1 of "exceeds 1" is a claim the cited event must hold.
        assert self.found("率比は1.34で、1を超える") == [("number-not-cited", "1")]

    def test_a_decision_may_name_nodes_and_the_round(self, tmp_path: Path) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))
        reason = "LIB-Q03 と LIB-Q02 は互いを待たない。1回目の振り返りで152件と分かった"
        tree = decided_tree(go_to_q03(reason, "LIB-H01-E01"))

        assert tree_check.check_last_decision(tree, tmp_path) == []

    def test_a_decision_naming_a_round_not_yet_taken_is_refused(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))
        tree = decided_tree(go_to_q03("5回目の振り返りで決めた", "LIB-H01-E01"))

        found = tree_check.check_last_decision(tree, tmp_path)

        assert [(v.kind, v.text) for v in found] == [("number-not-cited", "5")]


def write_tree(base: Path, tree: QuestionTree) -> Path:
    path = base / "themes" / "LIB_tree.yaml"
    atomic_write_yaml(
        path, tree.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
    )
    return path


def write_journal(base: Path, design_id: str, *events: tuple[int, object]) -> None:
    design_journal.write_journal(
        design_id,
        {
            "events": [
                {"id": f"{design_id}-E{n:02d}", "type": "observe", "content": content}
                for n, content in events
            ]
        },
        base_dir=base,
    )


def answered_tree(text: str, *cites: str) -> QuestionTree:
    return tree_with(
        node(
            "LIB-Q02",
            "LIB-Q01",
            design_ids=["LIB-H01"],
            answers=[answer_of(claim(text, *cites))],
        )
    )


def snapshot(base: Path) -> dict[str, bytes | None]:
    return {
        str(p.relative_to(base)): p.read_bytes() if p.is_file() else None
        for p in sorted(base.rglob("*"))
    }


class TestCheckTheme:
    def test_it_reads_the_journal_of_each_cited_design(self, tmp_path: Path) -> None:
        write_tree(tmp_path, answered_tree("期限切れは152件", "LIB-H01-E01"))
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))

        assert tree_check.check_theme("LIB", tmp_path) == []

    def test_a_statement_of_the_analysts_view_is_checked_like_any_other(
        self, tmp_path: Path
    ) -> None:
        view = claim("延ばすべきだ", "LIB-H01-E09") | {"analyst_view": True}
        write_tree(
            tmp_path,
            tree_with(
                node(
                    "LIB-Q02",
                    "LIB-Q01",
                    design_ids=["LIB-H01"],
                    answers=[answer_of(view)],
                )
            ),
        )
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))

        found = tree_check.check_theme("LIB", tmp_path)

        assert [(v.kind, v.text) for v in found] == [("missing-event", "LIB-H01-E09")]

    def test_a_journal_file_that_does_not_exist_makes_the_cite_missing(
        self, tmp_path: Path
    ) -> None:
        write_tree(tmp_path, answered_tree("記録", "LIB-H01-E01"))

        found = tree_check.check_theme("LIB", tmp_path)

        assert [v.kind for v in found] == ["missing-event"]

    def test_an_event_without_content_holds_no_numbers(self, tmp_path: Path) -> None:
        write_tree(tmp_path, answered_tree("3件", "LIB-H01-E01"))
        write_journal(tmp_path, "LIB-H01", (1, None))

        found = tree_check.check_theme("LIB", tmp_path)

        assert [(v.kind, v.text) for v in found] == [("number-not-cited", "3")]

    def test_content_written_as_a_bare_number_is_read_as_its_text(
        self, tmp_path: Path
    ) -> None:
        write_tree(tmp_path, answered_tree("割合は34.6%", "LIB-H01-E01"))
        write_journal(tmp_path, "LIB-H01", (1, 34.6))

        assert tree_check.check_theme("LIB", tmp_path) == []

    def test_an_event_filed_in_the_journal_of_another_design_is_missing(
        self, tmp_path: Path
    ) -> None:
        tree = tree_with(
            node(
                "LIB-Q02",
                "LIB-Q01",
                design_ids=["LIB-H01", "LIB-H02"],
                answers=[answer_of(claim("999件", "LIB-H01-E01", "LIB-H02-E05"))],
            )
        )
        write_tree(tmp_path, tree)
        design_journal.write_journal(
            "LIB-H01",
            {
                "events": [
                    {"id": "LIB-H01-E01", "content": "記録"},
                    {"id": "LIB-H02-E05", "content": "999件"},
                ]
            },
            base_dir=tmp_path,
        )

        found = tree_check.check_theme("LIB", tmp_path)

        assert [(v.kind, v.text) for v in found] == [
            ("missing-event", "LIB-H02-E05"),
            ("number-not-cited", "999"),
        ]

    def test_an_event_whose_id_is_not_text_is_skipped(self, tmp_path: Path) -> None:
        write_tree(tmp_path, answered_tree("記録", "LIB-H01-E01"))
        design_journal.write_journal(
            "LIB-H01", {"events": [{"id": ["x"], "content": "記録"}]}, base_dir=tmp_path
        )

        found = tree_check.check_theme("LIB", tmp_path)

        assert [v.kind for v in found] == ["missing-event"]

    def test_a_cited_id_that_two_events_share_cannot_be_checked(
        self, tmp_path: Path
    ) -> None:
        write_tree(tmp_path, answered_tree("152件", "LIB-H01-E01"))
        design_journal.write_journal(
            "LIB-H01",
            {
                "events": [
                    {"id": "LIB-H01-E01", "content": "152件"},
                    {"id": "LIB-H01-E01", "content": "80件"},
                ]
            },
            base_dir=tmp_path,
        )

        with pytest.raises(ValueError, match="LIB-H01-E01"):
            tree_check.check_theme("LIB", tmp_path)

    def test_a_journal_that_is_not_a_mapping_cannot_be_checked(
        self, tmp_path: Path
    ) -> None:
        write_tree(tmp_path, answered_tree("152件", "LIB-H01-E01"))
        journal = tmp_path / "designs" / "LIB-H01_journal.yaml"
        journal.parent.mkdir(parents=True, exist_ok=True)
        journal.write_text("- id: LIB-H01-E01\n  content: 152件\n", encoding="utf-8")

        with pytest.raises(ValueError, match="LIB-H01_journal.yaml"):
            tree_check.check_theme("LIB", tmp_path)

    def test_a_tree_that_names_another_theme_cannot_be_checked(
        self, tmp_path: Path
    ) -> None:
        data = answered_tree("記録", "LIB-H01-E01").model_dump(
            mode="json", exclude_none=True, exclude_defaults=True
        )
        other = json.loads(json.dumps(data).replace("LIB", "FP"))
        atomic_write_yaml(tmp_path / "themes" / "LIB_tree.yaml", other)

        with pytest.raises(ValueError, match="does not match"):
            tree_check.check_theme("LIB", tmp_path)

    def test_a_journal_without_an_event_list_has_no_events(
        self, tmp_path: Path
    ) -> None:
        write_tree(tmp_path, answered_tree("記録", "LIB-H01-E01"))
        design_journal.write_journal("LIB-H01", {"events": "none"}, base_dir=tmp_path)

        found = tree_check.check_theme("LIB", tmp_path)

        assert [v.kind for v in found] == ["missing-event"]

    def test_it_writes_nothing(self, tmp_path: Path) -> None:
        write_tree(tmp_path, answered_tree("152件", "LIB-H01-E01"))
        write_journal(tmp_path, "LIB-H01", (1, "記録"))
        before = snapshot(tmp_path)

        tree_check.check_theme("LIB", tmp_path)

        assert snapshot(tmp_path) == before

    def test_it_creates_no_designs_directory_when_none_exists(
        self, tmp_path: Path
    ) -> None:
        write_tree(tmp_path, answered_tree("記録", "LIB-H01-E01"))

        tree_check.check_theme("LIB", tmp_path)

        assert not (tmp_path / "designs").exists()


class TestCheckTree:
    def test_it_checks_a_tree_that_is_not_on_disk(self, tmp_path: Path) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))

        found = tree_check.check_tree(
            answered_tree("期限切れは999件", "LIB-H01-E01"), tmp_path
        )

        assert [(v.kind, v.text) for v in found] == [("number-not-cited", "999")]


def decided_tree(*decisions: dict) -> QuestionTree:
    """LIB-Q02 links LIB-H01 and is answered at round 1; LIB-Q03 links LIB-H02.

    The tree starts at LIB-Q02, then takes *decisions*. LIB-H03 is on no node.
    """
    tree = tree_with(
        node(
            "LIB-Q02",
            "LIB-Q01",
            design_ids=["LIB-H01"],
            answers=[answer_of(claim("記録", "LIB-H01-E01"))],
        ),
        node("LIB-Q03", "LIB-Q01", design_ids=["LIB-H02"]),
    )
    start = {"round": 0, "kind": "start", "node_id": "LIB-Q02", "reason": "最初"}
    return QuestionTree.model_validate(
        tree.model_dump(mode="json") | {"decisions": [start, *decisions]}
    )


def go_to_q03(reason: str, *cites: str) -> dict:
    return {
        "round": 1,
        "kind": "return",
        "node_id": "LIB-Q03",
        "reason": reason,
        "cites": list(cites),
    }


EVENTS = {
    "LIB-H01-E01": "期限切れは152件、取消を除くと34.6%",
    "LIB-H02-E01": "通知は2日前",
}


class TestAnAnswerKeepsItsOwnBranch:
    def test_the_answers_are_still_held_to_their_own_branch(self) -> None:
        # US-2 AC 3: what a decision may cite does not widen what an answer may cite.
        tree = tree_with(
            node(
                "LIB-Q02",
                "LIB-Q01",
                design_ids=["LIB-H01"],
                answers=[answer_of(claim("通知は2日前", "LIB-H02-E01"))],
            ),
            node("LIB-Q03", "LIB-Q01", design_ids=["LIB-H02"]),
        )
        found = find_violations(tree, EVENTS)
        assert [(v.kind, v.text) for v in found] == [("unlinked-design", "LIB-H02-E01")]


class TestCheckLastDecision:
    """Epic 34, US-4 AC 2 (ADR-0058): a decision that cites is held to what it cites."""

    def test_a_cite_the_journal_does_not_hold_is_a_missing_event(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))
        tree = decided_tree(go_to_q03("数え方は定まった", "LIB-H01-E09"))

        assert tree_check.check_last_decision(tree, tmp_path) == [
            DecisionViolation(2, 1, "missing-event", "LIB-H01-E09")
        ]

    def test_a_cite_of_a_design_on_no_node_is_an_unlinked_design(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H03", (1, "無関係"))
        tree = decided_tree(go_to_q03("数え方は定まった", "LIB-H03-E01"))

        found = tree_check.check_last_decision(tree, tmp_path)

        assert [(v.kind, v.text) for v in found] == [("unlinked-design", "LIB-H03-E01")]

    def test_a_decision_may_cite_a_design_linked_anywhere_in_the_tree(
        self, tmp_path: Path
    ) -> None:
        # The result of one node is the reason to go to another, so the cite is
        # not held to the branch of the node the decision names.
        write_journal(tmp_path, "LIB-H02", (1, "通知は2日前"))
        tree = decided_tree(
            go_to_q03("数え方は定まった"),
            {**go_to_q03("通知は2日前に届く", "LIB-H02-E01"), "node_id": "LIB-Q02"},
        )

        assert tree_check.check_last_decision(tree, tmp_path) == []

    def test_a_number_that_no_cited_event_holds_is_not_cited(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件、取消を除くと34.6%"))
        tree = decided_tree(go_to_q03("期限切れは153件と多い", "LIB-H01-E01"))

        assert tree_check.check_last_decision(tree, tmp_path) == [
            DecisionViolation(2, 1, "number-not-cited", "153")
        ]

    def test_a_number_only_an_uncited_event_holds_is_not_cited(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))
        write_journal(tmp_path, "LIB-H02", (1, "通知は2日前"))
        tree = decided_tree(go_to_q03("通知は2日前に届く", "LIB-H01-E01"))

        found = tree_check.check_last_decision(tree, tmp_path)

        assert [(v.kind, v.text) for v in found] == [("number-not-cited", "2")]

    def test_it_reads_the_journal_of_each_design_a_decision_cites(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))
        tree = decided_tree(go_to_q03("期限切れは152件と分かった", "LIB-H01-E01"))

        assert tree_check.check_last_decision(tree, tmp_path) == []

    def test_a_journal_file_that_does_not_exist_makes_the_cite_missing(
        self, tmp_path: Path
    ) -> None:
        tree = decided_tree(go_to_q03("数え方は定まった", "LIB-H01-E01"))

        found = tree_check.check_last_decision(tree, tmp_path)

        assert [v.kind for v in found] == ["missing-event"]

    def test_a_cited_id_that_two_events_share_cannot_be_checked(
        self, tmp_path: Path
    ) -> None:
        design_journal.write_journal(
            "LIB-H01",
            {
                "events": [
                    {"id": "LIB-H01-E01", "type": "observe", "content": "152件"},
                    {"id": "LIB-H01-E01", "type": "observe", "content": "153件"},
                ]
            },
            base_dir=tmp_path,
        )
        tree = decided_tree(go_to_q03("数え方は定まった", "LIB-H01-E01"))

        with pytest.raises(ValueError, match="appears twice"):
            tree_check.check_last_decision(tree, tmp_path)

    def test_only_the_last_decision_is_checked(self, tmp_path: Path) -> None:
        # An earlier decision is history: its journal is not even read.
        tree = decided_tree(
            go_to_q03("数え方は定まった", "LIB-H01-E09"),
            {**go_to_q03("戻る"), "node_id": "LIB-Q02"},
        )

        assert tree_check.check_last_decision(tree, tmp_path) == []
        assert not (tmp_path / "designs").exists()

    def test_it_reads_no_journal_when_the_decision_does_not_cite(
        self, tmp_path: Path
    ) -> None:
        tree = decided_tree(go_to_q03("数え方は定まった"))

        assert tree_check.check_last_decision(tree, tmp_path) == []
        assert not (tmp_path / "designs").exists()


def run_main(
    capsys: pytest.CaptureFixture[str], base: Path, theme: str = "LIB"
) -> tuple[int, str, str]:
    code = tree_check._main(["--theme", theme, "--base-dir", str(base)])
    out = capsys.readouterr()
    return code, out.out, out.err


class TestMain:
    def test_it_exits_0_and_prints_no_violations_for_a_clean_tree(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        write_tree(tmp_path, answered_tree("152件", "LIB-H01-E01"))
        write_journal(tmp_path, "LIB-H01", (1, "152件"))

        code, out, _ = run_main(capsys, tmp_path)

        assert code == 0
        assert json.loads(out) == {
            "tree": str(tmp_path / "themes" / "LIB_tree.yaml"),
            "violations": [],
        }

    def test_it_exits_1_and_prints_each_violation(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        write_tree(tmp_path, answered_tree("153件", "LIB-H01-E01"))
        write_journal(tmp_path, "LIB-H01", (1, "152件"))

        code, out, _ = run_main(capsys, tmp_path)

        assert code == 1
        assert json.loads(out)["violations"] == [
            {
                "node_id": "LIB-Q02",
                "round": 1,
                "statement": 1,
                "kind": "number-not-cited",
                "text": "153",
                "fix": tree_check.NUMBER_FIX,
            }
        ]

    def test_a_short_id_of_a_linked_design_is_answered_with_the_full_id(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        write_tree(tmp_path, answered_tree("H01 では152件", "LIB-H01-E01"))
        write_journal(tmp_path, "LIB-H01", (1, "152件"))

        code, out, _ = run_main(capsys, tmp_path)

        assert code == 1
        (shown,) = json.loads(out)["violations"]
        assert shown["text"] == "01"
        assert shown["fix"].endswith(
            "If 01 is the number of the design H01, write its full id, LIB-H01: "
            "the full id of a linked design is not counted."
        )

    def test_it_keeps_non_ascii_text_unescaped(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        base = tmp_path / "図書館"
        write_tree(base, answered_tree("記録", "LIB-H01-E01"))
        write_journal(base, "LIB-H01", (1, "記録"))

        _, out, _ = run_main(capsys, base)

        assert "図書館" in out

    @pytest.mark.parametrize("theme", ["lib", "../LIB", "LIB X"])
    def test_it_exits_2_for_a_theme_id_that_is_not_one(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str], theme: str
    ) -> None:
        code, out, err = run_main(capsys, tmp_path, theme)

        assert (code, out) == (2, "")
        assert err.startswith("tree_check: ")

    def test_it_exits_2_when_the_theme_has_no_tree(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code, out, err = run_main(capsys, tmp_path)

        assert (code, out) == (2, "")
        assert "no question tree" in err

    def test_it_exits_2_for_a_tree_that_fails_the_schema(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        atomic_write_yaml(tmp_path / "themes" / "LIB_tree.yaml", {"theme_id": "LIB"})

        code, out, err = run_main(capsys, tmp_path)

        assert (code, out) == (2, "")
        assert err.startswith("tree_check: ")

    def test_it_exits_2_for_yaml_that_cannot_be_read(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = tmp_path / "themes" / "LIB_tree.yaml"
        path.parent.mkdir()
        path.write_text("nodes: [unclosed", encoding="utf-8")

        code, out, err = run_main(capsys, tmp_path)

        assert (code, out) == (2, "")
        assert err.startswith("tree_check: ")

    def test_it_exits_2_not_1_when_the_check_fails_in_a_way_nobody_foresaw(
        self,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        def broken(*_: object) -> list[Violation]:
            raise RuntimeError("boom")

        monkeypatch.setattr(tree_check, "check_theme", broken)

        code, out, err = run_main(capsys, tmp_path)

        assert (code, out) == (2, "")
        assert err.startswith("tree_check: ")

    def test_it_requires_a_theme(self) -> None:
        with pytest.raises(SystemExit) as exc:
            tree_check._main([])
        assert exc.value.code == 2

    def test_it_creates_nothing_when_the_base_dir_is_empty(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run_main(capsys, tmp_path)

        assert list(tmp_path.iterdir()) == []


def stated_tree(*statements: dict) -> QuestionTree:
    """The subject answered with *statements*; LIB-Q02 links LIB-H01 and LIB-H02."""
    tree = tree_with(node("LIB-Q02", "LIB-Q01", design_ids=["LIB-H01", "LIB-H02"]))
    data = tree.model_dump(mode="json", exclude_none=True, exclude_defaults=True)
    data["nodes"][0]["answers"] = [answer_of(*statements)]
    return QuestionTree.model_validate(data)


VERDICT_EVENTS = {"LIB-H01-E01": "期限切れは減った", "LIB-H02-E01": "取消は少ない"}


def strength_violations(tree: QuestionTree, *without_verdict: str) -> list[tuple]:
    found = find_violations(
        tree, VERDICT_EVENTS, without_verdict=frozenset(without_verdict)
    )
    return [(v.node_id, v.statement, v.kind, v.text) for v in found]


class TestAStatedClaimNeedsAVerdict:
    """Epic 38, US-2 AC 4: a stated claim cites no judging analysis without a verdict."""

    STATED = claim("期限切れは減った", "LIB-H01-E01") | {"strength": "stated"}

    def test_a_stated_claim_citing_an_analysis_without_a_verdict_is_refused(
        self,
    ) -> None:
        found = strength_violations(stated_tree(self.STATED), "LIB-H01")

        assert found == [("LIB-Q01", 1, "stated-without-verdict", "LIB-H01")]

    def test_a_stated_claim_citing_only_analyses_that_need_none_passes(self) -> None:
        assert strength_violations(stated_tree(self.STATED), "LIB-H02") == []

    @pytest.mark.parametrize("mark", [{"strength": "suggested"}, {}])
    def test_a_claim_that_is_not_stated_may_cite_it(self, mark: dict) -> None:
        said = claim("期限切れは減った", "LIB-H01-E01") | mark

        assert strength_violations(stated_tree(said), "LIB-H01") == []

    def test_each_analysis_without_a_verdict_is_named_once(self) -> None:
        said = claim("減った", "LIB-H01-E01", "LIB-H02-E01", "LIB-H01-E01") | {
            "strength": "stated"
        }

        found = strength_violations(stated_tree(said), "LIB-H01", "LIB-H02")

        assert [text for *_, text in found] == ["LIB-H01", "LIB-H02"]

    def test_the_violation_says_what_to_do_next(self) -> None:
        (violation,) = find_violations(
            stated_tree(self.STATED),
            VERDICT_EVENTS,
            without_verdict=frozenset({"LIB-H01"}),
        )

        assert (
            "suggested"
            in tree_check.reported(violation, stated_tree(self.STATED))["fix"]
        )


def save_design(base: Path, design_id: str, status: str, **fields: object) -> None:
    """A confirmation at *status*, unless *fields* make it another form."""
    design = AnalysisDesign.model_validate(
        {
            "id": design_id,
            "theme_id": "LIB",
            "title": "期限の延長",
            "hypothesis_statement": "延ばすと期限切れが減る",
            "hypothesis_background": "受け取りに来られない人がいる",
            "status": status,
        }
        | fields
    )
    atomic_write_yaml(
        base / "designs" / f"{design_id}_hypothesis.yaml",
        design.model_dump(mode="json", exclude_none=True),
    )


class TestTheVerdictIsReadFromTheDesign:
    STATED = claim("期限切れは減った", "LIB-H01-E01") | {"strength": "stated"}

    def checked(self, base: Path, *statements: dict) -> list[tuple[str, str]]:
        write_tree(base, stated_tree(*statements))
        write_journal(base, "LIB-H01", (1, "期限切れは減った"))
        return [(v.kind, v.text) for v in tree_check.check_theme("LIB", base)]

    @pytest.mark.parametrize("status", ["analyzing", "inconclusive"])
    def test_a_confirmation_without_a_verdict_stops_a_stated_claim(
        self, tmp_path: Path, status: str
    ) -> None:
        save_design(tmp_path, "LIB-H01", status)

        assert self.checked(tmp_path, self.STATED) == [
            ("stated-without-verdict", "LIB-H01")
        ]

    @pytest.mark.parametrize("status", ["supported", "rejected"])
    def test_a_confirmation_with_a_verdict_lets_it_pass(
        self, tmp_path: Path, status: str
    ) -> None:
        save_design(tmp_path, "LIB-H01", status)

        assert self.checked(tmp_path, self.STATED) == []

    @pytest.mark.parametrize("status", ["analyzing", "explored"])
    def test_an_exploration_needs_no_verdict(self, tmp_path: Path, status: str) -> None:
        save_design(
            tmp_path,
            "LIB-H01",
            status,
            analysis_intent="exploratory",
            hypothesis_statement=None,
            hypothesis_background=None,
            exploration_question="期限切れは減ったか",
            exploration_background="受け取りに来られない人がいる",
        )

        assert self.checked(tmp_path, self.STATED) == []

    def test_a_tree_without_a_stated_claim_reads_no_design(
        self, tmp_path: Path
    ) -> None:
        # A tree saved before the mark existed is checked as it was (ADR-0079 5).
        unmarked = claim("期限切れは減った", "LIB-H01-E01")

        assert self.checked(tmp_path, unmarked) == []


class TestCheckReason:
    """Epic 39 US-3 (ADR-0086): the reason of a judgment is held to what it cites."""

    @staticmethod
    def _reason(*cites: str, problem: str = "数え方を決める") -> JudgmentReason:
        return JudgmentReason(
            problem=problem,
            options=["含める", "除く"],
            deciding_criterion="取消は延長で変わらない",
            cites=list(cites),
        )

    def test_a_reason_whose_numbers_are_all_cited_passes(self, tmp_path: Path) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件、取消を除くと34.6%"))
        reason = self._reason("LIB-H01-E01", problem="期限切れ152件を34.6%で見る")

        assert tree_check.check_reason(decided_tree(), reason, tmp_path) == []

    def test_a_number_no_cited_event_holds_is_not_cited(self, tmp_path: Path) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))
        reason = self._reason("LIB-H01-E01", problem="期限切れは153件")

        found = tree_check.check_reason(decided_tree(), reason, tmp_path)

        assert found == [ReasonViolation("number-not-cited", "153")]

    def test_a_number_in_an_option_or_the_criterion_is_held_too(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))
        reason = JudgmentReason(
            problem="数え方を決める",
            options=["含める", "77件に絞る"],
            deciding_criterion="88件を超えるか",
            cites=["LIB-H01-E01"],
        )

        found = tree_check.check_reason(decided_tree(), reason, tmp_path)

        assert [v.text for v in found] == ["77", "88"]

    def test_the_names_of_the_tree_are_not_numbers(self, tmp_path: Path) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))
        reason = self._reason("LIB-H01-E01", problem="LIB-Q03 と LIB-H02-E01 を比べる")

        assert tree_check.check_reason(decided_tree(), reason, tmp_path) == []

    def test_a_cite_the_journal_does_not_hold_is_a_missing_event(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))

        found = tree_check.check_reason(
            decided_tree(), self._reason("LIB-H01-E09"), tmp_path
        )

        assert found == [ReasonViolation("missing-event", "LIB-H01-E09")]

    def test_a_cite_of_a_design_on_no_node_is_an_unlinked_design(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H03", (1, "無関係"))

        found = tree_check.check_reason(
            decided_tree(), self._reason("LIB-H03-E01"), tmp_path
        )

        assert found == [ReasonViolation("unlinked-design", "LIB-H03-E01")]

    def test_a_cite_in_another_branch_is_fine(self, tmp_path: Path) -> None:
        write_journal(tmp_path, "LIB-H02", (1, "通知は2日前"))
        reason = self._reason("LIB-H02-E01", problem="通知は2日前")

        assert tree_check.check_reason(decided_tree(), reason, tmp_path) == []

    def test_a_number_in_a_reason_that_cites_nothing_is_not_cited(
        self, tmp_path: Path
    ) -> None:
        # Unlike a decision (ADR-0058): a reason states only numbers on record.
        found = tree_check.check_reason(
            decided_tree(), self._reason(problem="999件"), tmp_path
        )

        assert found == [ReasonViolation("number-not-cited", "999")]

    def test_a_reason_without_a_number_may_cite_nothing(self, tmp_path: Path) -> None:
        assert tree_check.check_reason(decided_tree(), self._reason(), tmp_path) == []

    def test_a_cited_id_two_events_share_stops_the_check(self, tmp_path: Path) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "一つ目"), (1, "二つ目"))

        with pytest.raises(ValueError, match="twice"):
            tree_check.check_reason(
                decided_tree(), self._reason("LIB-H01-E01"), tmp_path
            )

    def test_a_violation_is_reported_with_its_fix_like_a_decision(
        self, tmp_path: Path
    ) -> None:
        write_journal(tmp_path, "LIB-H01", (1, "期限切れは152件"))
        (found,) = tree_check.check_reason(
            decided_tree(), self._reason("LIB-H01-E01", problem="153件"), tmp_path
        )

        assert tree_check.reported(found, decided_tree()) == {
            "kind": "number-not-cited",
            "text": "153",
            "fix": tree_check.NUMBER_FIX,
        }

    def test_the_digits_of_a_linked_design_are_answered_with_its_full_id(
        self, tmp_path: Path
    ) -> None:
        # #398: the fix names the full id of the theme, never a placeholder.
        (found,) = tree_check.check_reason(
            decided_tree(), self._reason(problem="H02 の結果を見るか"), tmp_path
        )

        assert tree_check.reported(found, decided_tree())["fix"] == (
            f"{tree_check.NUMBER_FIX} If 02 is the number of the design H02, write "
            "its full id, LIB-H02: the full id of a linked design is not counted."
        )

    def test_the_digits_of_a_design_the_tree_does_not_link_get_no_full_id(
        self, tmp_path: Path
    ) -> None:
        # The full id of LIB-H03 would be counted too, so the fix does not offer it.
        (found,) = tree_check.check_reason(
            decided_tree(), self._reason(problem="H03 の結果を見るか"), tmp_path
        )

        assert (
            tree_check.reported(found, decided_tree())["fix"] == tree_check.NUMBER_FIX
        )

    def test_no_fix_holds_a_placeholder_left_to_fill(self) -> None:
        for fix in (tree_check.NUMBER_FIX, tree_check.VERDICT_FIX, tree_check.MARK_FIX):
            assert not re.search(r"<[A-Z_]+>", fix)
