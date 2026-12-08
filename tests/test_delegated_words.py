"""The words a page, a note and a report say of a delegated judgment (Epic 39, Story #394).

US-3 AC 2 and AC 3: a record that holds the mark ``delegated`` is said to be decided
by the agent the analyst delegated to, in the same words everywhere, and the code
decides from the mark whether to say so.
"""

from __future__ import annotations

from insight_blueprint.models.delegation import DelegatedJudgment, Delegation
from insight_blueprint.models.tree import AnswerStatement, StatementKind, Strength
from skills._shared.delegated_words import (
    DELEGATED_MARK,
    JUDGMENT_HEADERS,
    JUDGMENTS_LEAD,
    JudgmentRow,
    delegated_mark,
    first_said,
    judgments_html,
    row_cells,
)
from skills._shared.design_note import NoteEvent
from skills._shared.tree_words import (
    STRENGTH_MEANING,
    judgment_rows,
    statement_text,
)
from tests.tree_io._support import passing_checks

REASON = {
    "problem": "退会の多い月を言い切るか",
    "options": ["言える", "示唆まで"],
    "deciding_criterion": "判定が支持で、反対の証拠が無い",
    "cites": [],
}


def _judgment(judgment_id: str, gate: str, targets: list[str]) -> DelegatedJudgment:
    return DelegatedJudgment.model_validate(
        {
            "id": judgment_id,
            "gate": gate,
            "targets": targets,
            "reason": REASON,
            "created_at": "2026-12-08T10:00:00+09:00",
            "checks": passing_checks(gate, targets),
        }
    )


def _record(*judgments: DelegatedJudgment) -> Delegation:
    return Delegation.model_validate(
        {
            "theme_id": "GYM",
            "scopes": [
                {
                    "gates": ["endings", "strength", "next_question", "handover_check"],
                    "until": {"kind": "rounds", "rounds": 3},
                    "started_at": "2026-12-08T09:00:00+09:00",
                    "judgments": [j.model_dump(mode="json") for j in judgments],
                }
            ],
        }
    )


def _claim(*, strength: Strength | None, delegated: str | None) -> AnswerStatement:
    return AnswerStatement(
        kind=StatementKind.claim,
        text="入会から間もない月の退会が多い",
        cites=["GYM-H01-E01"],
        strength=strength,
        delegated=delegated,
    )


class TestTheMarkIsSaidFromTheRecord:
    def test_a_record_without_the_mark_says_nothing(self) -> None:
        assert delegated_mark(None) == ""

    def test_a_record_with_the_mark_says_it_was_decided_when_delegated(self) -> None:
        assert delegated_mark("GYM-J01") == DELEGATED_MARK == "（任されて決めた）"


def _event(delegated: str | None) -> NoteEvent:
    return NoteEvent(
        id="GYM-H01-E03",
        type="conclude",
        direction=None,
        content="入会から間もない月の退会が多い",
        created_at="",
        delegated=delegated,
    )


class TestAJournalEventIsMarkedWhereItIsSaidFirst:
    """The note follows the rule the page follows (decision the-mark-is-said-where-the-record-first-appears)."""

    def test_an_event_written_when_delegated_is_marked(self) -> None:
        assert first_said(_event("GYM-J01")) == DELEGATED_MARK

    def test_an_event_the_analyst_wrote_holds_no_mark(self) -> None:
        assert first_said(_event(None)) == ""


class TestAStrengthChosenWhenDelegatedIsToldApart:
    """AC 3."""

    def test_the_analysts_choice_holds_no_mark(self) -> None:
        assert first_said(_claim(strength=Strength.stated, delegated=None)) == ""

    def test_a_delegated_choice_is_marked_where_it_is_said_first(self) -> None:
        statement = _claim(strength=Strength.stated, delegated="GYM-J01")
        assert first_said(statement) == DELEGATED_MARK

    def test_a_delegated_statement_without_a_strength_holds_no_mark(self) -> None:
        # The mark says the agent chose how far to say it; the human read it as
        # meaningless on a statement no one chose a strength for.
        assert first_said(_claim(strength=None, delegated="GYM-J01")) == ""

    def test_a_list_says_the_strength_and_leaves_the_mark_to_the_first_place(
        self,
    ) -> None:
        # A section that repeats a statement holds no mark unless it asks for one.
        statement = _claim(strength=Strength.stated, delegated="GYM-J01")
        _, _, said = statement_text(statement)
        assert said == "入会から間もない月の退会が多い（言える）"

    def test_the_lead_of_the_judgments_says_who_chose_a_marked_strength(self) -> None:
        assert DELEGATED_MARK in JUDGMENTS_LEAD
        assert "（言える）" in JUDGMENTS_LEAD
        assert "エージェントが選んだ" in JUDGMENTS_LEAD

    def test_the_meaning_of_a_strength_is_as_before_for_a_theme_without_marks(
        self,
    ) -> None:
        assert DELEGATED_MARK not in STRENGTH_MEANING


class TestTheRowsOfTheJudgments:
    def test_a_judgment_in_the_record_says_what_it_decided_and_why(self) -> None:
        record = _record(_judgment("GYM-J01", "endings", ["GYM-H01", "GYM-H02"]))

        (row,) = judgment_rows(record, ["GYM-J01"])

        assert row_cells(row) == (
            "GYM-J01",
            "分析の終え方: GYM-H01、GYM-H02",
            REASON["problem"],
            "言える／示唆まで",
            REASON["deciding_criterion"],
        )

    def test_the_round_of_a_strength_is_said_as_the_analyst_counts_it(self) -> None:
        record = _record(_judgment("GYM-J01", "strength", ["2"]))

        (row,) = judgment_rows(record, ["GYM-J01"])

        assert row.what == "主題への答えをどこまで言い切るか: 2回目の振り返り"

    def test_each_gate_is_said_in_the_words_the_delegation_asks_with(self) -> None:
        record = _record(
            _judgment("GYM-J01", "handover_check", ["GYM-H01"]),
            _judgment("GYM-J02", "next_question", ["GYM-Q05"]),
        )

        whats = [r.what for r in judgment_rows(record, ["GYM-J01", "GYM-J02"])]

        assert whats == [
            "分析を任せる前の確認: GYM-H01",
            "次に調べる論点: GYM-Q05",
        ]

    def test_a_mark_whose_judgment_is_not_in_the_record_is_still_listed(self) -> None:
        record = _record(_judgment("GYM-J01", "endings", ["GYM-H01"]))

        rows = judgment_rows(record, ["GYM-J01", "GYM-J09"])

        assert [r.id for r in rows] == ["GYM-J01", "GYM-J09"]
        assert rows[1].judgment is None
        assert "この判断の理由は残っていない" in row_cells(rows[1])[1]

    def test_no_record_lists_every_mark_as_missing(self) -> None:
        (row,) = judgment_rows(None, ["GYM-J01"])
        assert row.judgment is None

    def test_an_id_named_twice_is_listed_once_in_the_order_first_named(self) -> None:
        record = _record(
            _judgment("GYM-J01", "endings", ["GYM-H01"]),
            _judgment("GYM-J02", "endings", ["GYM-H02"]),
        )

        rows = judgment_rows(record, ["GYM-J02", "GYM-J01", "GYM-J02"])

        assert [r.id for r in rows] == ["GYM-J02", "GYM-J01"]


class TestTheSectionOfTheJudgments:
    def test_no_rows_give_no_section(self) -> None:
        assert judgments_html((), id_="judgments") is None

    def test_the_section_lists_each_row_under_the_headers(self) -> None:
        row = JudgmentRow(
            "GYM-J01",
            "分析の終え方: GYM-H01",
            _judgment("GYM-J01", "endings", ["GYM-H01"]),
        )

        html = judgments_html((row,), id_="judgments")

        assert html is not None
        assert 'id="judgments"' in html
        assert "任されて決めたこと" in html
        for header in JUDGMENT_HEADERS:
            assert header in html
        assert REASON["problem"] in html

    def test_the_text_of_a_reason_is_escaped(self) -> None:
        judgment = _judgment("GYM-J01", "endings", ["GYM-H01"]).model_copy(
            update={
                "reason": _judgment(
                    "GYM-J01", "endings", ["GYM-H01"]
                ).reason.model_copy(update={"problem": "<script>alert(1)</script>"})
            }
        )
        html = judgments_html((JudgmentRow("GYM-J01", "x", judgment),), id_="j")

        assert html is not None
        assert "<script>" not in html


def test_a_round_written_by_hand_as_words_is_said_as_written() -> None:
    """The record names a strength target by its number; a hand edit must not stop the page."""
    judgment = _judgment("GYM-J01", "strength", ["3回目"])

    (row,) = judgment_rows(_record(judgment), ["GYM-J01"])

    assert row.what == "主題への答えをどこまで言い切るか: 3回目"
