"""Structure tests: /analysis-auto asks the scope the analyst delegates, and reads it from the record.

Epic 39 US-1 (ADR-0085, ADR-0086). The scope is asked once, written by
``tree_io delegate`` and read from ``delegation`` of ``tree_io position``; what
the chat said delegates nothing, and the analyst takes the judgments back with
``tree_io end-delegation``. The commands the skill shows are run against a
synthetic theme.
"""

from __future__ import annotations

import typing
from pathlib import Path

import pytest

from insight_blueprint.models.delegation import (
    DelegatedGate,
    DelegationState,
    Until,
)
from skills._shared import tree_io
from tests.skills._auto import auto, auto_step, gate_row, handover_part
from tests.skills._markdown import said_together, table_rows, unwrap
from tests.skills._shown import (
    SHOWN_FILES,
    missing_lead,
    questions_in,
    run_shown_commands,
    run_shown_line,
    shown_blocks,
)
from tests.skills._skill_text import references
from tests.tree_io._support import AIM, ROOT_QUESTION, _add

ASKING = "### Asking what is delegated"
READING = "### Reading what is delegated"
TAKING_BACK = "### Taking the judgments back"

UNTIL_KINDS = [
    typing.get_args(model.model_fields["kind"].annotation)[0]
    for model in typing.get_args(typing.get_args(Until)[0])
]


def _delegation() -> str:
    (path,) = [p for p in references("analysis-auto") if p.name == "delegation.md"]
    return path.read_text(encoding="utf-8")


def _first_cells(markdown: str) -> list[str]:
    """The first cell of every body row, without its backticks."""
    return [row[0].strip("`") for row in table_rows(markdown)[2:]]


@pytest.fixture
def started(tmp_path: Path) -> Path:
    insight = tmp_path / ".insight"
    tree_io.create_tree(
        theme_id="LIB", question=ROOT_QUESTION, aim=AIM, base_dir=insight
    )
    _add(insight)
    tree_io.decide(
        "LIB", kind="start", node_id="LIB-Q02", reason="最初に", base_dir=insight
    )
    return insight


class TestTheScopeIsAskedOnce:
    """AC 1."""

    def test_the_gate_policy_stops_for_what_is_delegated(self) -> None:
        _, keep, auto_cell = gate_row("delegation")

        assert "which judgments the analyst delegates" in keep
        assert "asked once" in keep
        assert "`tree_io delegate`" in auto_cell

    def test_the_skill_says_when_to_read_the_reference(self) -> None:
        pointer = unwrap(auto_step("## Delegated judgments"))

        assert "[references/delegation.md](references/delegation.md)" in pointer
        assert "before the walk goes on" in pointer

    def test_the_question_is_a_template_with_its_lead(self) -> None:
        (question,) = questions_in(handover_part(ASKING))

        assert missing_lead(question) == []

    def test_the_question_names_the_judgments(self) -> None:
        (question,) = questions_in(handover_part(ASKING))

        for words in (
            "分析を任せる前の確認",
            "データに合わせて分析の範囲を直すこと",
            "分析の終え方",
            "主題への答えをどこまで言い切るか",
            "次に調べる論点",
        ):
            assert words in question

    def test_every_gate_has_its_words_and_no_other_is_listed(self) -> None:
        gates = handover_part("#### The judgments")

        assert _first_cells(gates) == [gate.value for gate in DelegatedGate]

    def test_the_agent_never_guesses_the_scope(self) -> None:
        asking = unwrap(handover_part(ASKING))

        assert "Never choose a judgment or an end the analyst did not name" in asking

    def test_the_words_of_the_reference_are_read_with_the_shown_files(self) -> None:
        assert "skills/analysis-auto/references/delegation.md" in SHOWN_FILES


class TestTheScopeSaysWhereItEnds:
    """AC 2."""

    def test_every_end_has_its_words_and_no_other_is_listed(self) -> None:
        ends = handover_part("#### Where it ends")

        assert _first_cells(ends) == UNTIL_KINDS

    def test_the_question_asks_where_it_ends(self) -> None:
        (question,) = questions_in(handover_part(ASKING))

        assert "どこまで任せるか" in question

    def test_a_finished_scope_is_said_once_and_stays_finished(self) -> None:
        """Ending it writes nothing, so the record keeps that the scope ran out."""
        rows = {row[0].strip("`"): row for row in table_rows(handover_part(READING))}

        assert "say so once" in rows["finished"][2]
        assert said_together(
            handover_part(READING),
            "stays `finished`",
            "`tree_io end-delegation`",
            "writes nothing",
        )
        assert said_together(
            handover_part(TAKING_BACK), "reached its `until`", "writes nothing"
        )

    def test_a_time_is_written_and_said_in_one_form(self) -> None:
        ends = unwrap(handover_part("#### Where it ends"))

        assert "12月8日 18:00 まで" in ends
        assert "today" in ends

    def test_an_ended_scope_leaves_every_gate_to_the_analyst(self) -> None:
        rows = {row[0].strip("`"): row for row in table_rows(handover_part(READING))}

        for state in ("finished", "stopped", "none"):
            assert "every gate is the analyst's" in rows[state][2]


class TestTheScopeIsReadFromTheRecord:
    """AC 3."""

    def test_the_position_prints_what_is_delegated(self) -> None:
        located = unwrap(auto_step("### Step 1:"))

        assert "`delegation`" in located

    def test_what_the_chat_said_delegates_nothing(self) -> None:
        pointer = unwrap(auto_step("## Delegated judgments"))

        assert "What the analyst said in the chat delegates nothing" in pointer
        assert "`delegation.gates` of `tree_io position`" in pointer

    def test_every_state_is_read_and_no_other_is_listed(self) -> None:
        assert _first_cells(handover_part(READING)) == [
            s.value for s in DelegationState
        ]

    def test_the_shown_command_writes_what_the_position_reads(
        self, started: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        ran = run_shown_commands(handover_part(ASKING), started, monkeypatch)

        assert ran == ["delegate"]
        reading = tree_io.position("LIB", base_dir=started)["delegation"]
        assert reading["state"] == "active"
        assert reading["gates"]

    def test_the_record_is_never_written_by_hand(self) -> None:
        asking = unwrap(handover_part(ASKING))

        assert "Never write the delegation record yourself" in asking
        # hooks.json matches Write, Edit and MultiEdit only.
        assert "a script is not seen by the hook" in asking

    def test_the_round_of_several_nodes_reads_the_same_record(self) -> None:
        handed = unwrap(auto_step("### Step 3H: Hand several nodes over together"))

        assert "[delegation.md](delegation.md)" in handed


class TestTheAnalystTakesTheJudgmentsBack:
    """AC 4."""

    def test_the_shown_command_ends_the_scope(
        self, started: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        run_shown_commands(handover_part(ASKING), started, monkeypatch)

        assert (
            run_shown_line(
                handover_part(TAKING_BACK), "end-delegation", started, monkeypatch
            )
            == 0
        )
        reading = tree_io.position("LIB", base_dir=started)["delegation"]
        assert (reading["state"], reading["gates"]) == ("stopped", [])

    def test_the_analyst_may_take_them_back_at_any_point(self) -> None:
        taking_back = unwrap(handover_part(TAKING_BACK))

        assert "at any point" in taking_back
        assert "ask every gate as before" in taking_back

    def test_the_question_says_it_can_be_taken_back(self) -> None:
        (question,) = questions_in(handover_part(ASKING))

        assert "いつでもやめられます" in question

    def test_the_question_names_every_judgment_that_is_never_delegated(self) -> None:
        """ADR-0085 5."""
        (question,) = questions_in(handover_part(ASKING))

        for words in (
            "外へ送ること",
            "コストやリスクが高いときの判定",
            "宣言したデータソースの外への通信",
            "許可していないパッケージ",
            "データソースの登録",
            "論点を区切ること",
            "主題そのものを見直すこと",
            "任せた分析からの確認",
        ):
            assert words in question

    def test_what_is_said_after_a_command_asks_nothing(self) -> None:
        """The reports are templates too, so their words are read with the glossary."""
        reports = [
            block
            for heading in (ASKING, READING, TAKING_BACK)
            for block in shown_blocks(handover_part(heading))
            if block not in questions_in(handover_part(heading))
        ]

        assert len(reports) == 3


def test_the_skill_keeps_the_scope_out_of_the_tree() -> None:
    """The skills write the tree; the driver writes the delegation record alone."""
    assert "`tree_io delegate`" in unwrap(auto())
