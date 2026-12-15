"""Layer B, the part that reads the step records and joins the closing call hands over (Epic 41, Story 41.5)."""

from __future__ import annotations

from typing import Any

import pytest

from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.run import (
    CapturedStep,
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    JoinRecord,
    RunCapture,
)
from skills._shared.invariants import evaluate

held, broken, not_checkable = (
    InvariantOutcome.held,
    InvariantOutcome.broken,
    InvariantOutcome.not_checkable,
)

_KINDS = ("step_chain", "rows_grow_when_declared", "join_expectation")


def _design() -> AnalysisDesign:
    return AnalysisDesign.model_validate(
        {
            "id": "LIB-H01",
            "title": "t",
            "hypothesis_statement": "h",
            "hypothesis_background": "b",
            "metrics": [{"target": "rate"}],
            "updated_at": "2026-12-15T10:00:00+09:00",
        }
    )


def _step(
    before: int, after: int, cell: str = "data_prep", **rest: Any
) -> CapturedStep:
    return CapturedStep(rows_before=before, rows_after=after, cell=cell, **rest)


def _capture(
    *steps: CapturedStep,
    raw_rows: int | None = 1000,
    clean_rows: int | None = None,
    joins: list[JoinRecord] | None = None,
) -> RunCapture:
    main = [s for s in steps if not s.table and s.cell == "data_prep"]
    if clean_rows is None:
        clean_rows = main[-1].rows_after if main else raw_rows
    return RunCapture(
        steps=list(steps), joins=joins or [], raw_rows=raw_rows, clean_rows=clean_rows
    )


def _results(capture: RunCapture | None) -> list[InvariantResult]:
    results = evaluate(_design(), None, "", capture)
    return [r for r in results if r.layer is InvariantLayer.B and r.kind in _KINDS]


def _one(capture: RunCapture | None, kind: str) -> InvariantResult:
    [result] = [r for r in _results(capture) if r.kind == kind]
    return result


def test_the_three_rows_come_in_order_with_no_label() -> None:
    results = _results(_capture(_step(1000, 900)))
    assert [r.kind for r in results] == list(_KINDS)
    assert {r.label for r in results} == {""}


def test_a_run_without_the_closing_call_is_not_checkable() -> None:
    # US-3 AC 1: the step records come with the closing call.
    assert {r.outcome for r in _results(None)} == {not_checkable}


class TestTheStepsChain:
    def test_steps_that_follow_one_another_hold(self) -> None:
        result = _one(_capture(_step(1000, 900), _step(900, 850)), "step_chain")
        assert result.outcome is held
        assert result.observed == {"steps": 2, "gaps": 0}

    def test_rows_changed_between_two_steps_break(self) -> None:
        # Something outside tracked_pipe dropped 50 rows between the steps.
        result = _one(_capture(_step(1000, 900), _step(850, 800)), "step_chain")
        assert result.outcome is broken
        assert result.observed == {"steps": 2, "gaps": 1}

    def test_a_first_step_that_does_not_start_at_raw_df_breaks(self) -> None:
        result = _one(_capture(_step(950, 900), raw_rows=1000), "step_chain")
        assert result.outcome is broken
        assert result.observed["gaps"] == 1

    def test_a_last_step_that_is_not_df_clean_breaks(self) -> None:
        result = _one(_capture(_step(1000, 900), clean_rows=880), "step_chain")
        assert result.outcome is broken
        assert result.observed["gaps"] == 1

    def test_a_filter_at_load_is_not_the_first_step(self) -> None:
        # data_load reads 2000 rows and keeps 1000 as raw_df: the steps from raw_df start after it.
        capture = _capture(
            _step(2000, 1000, cell="data_load"), _step(1000, 900), raw_rows=1000
        )
        assert _one(capture, "step_chain").outcome is held

    def test_no_step_holds_when_df_clean_is_raw_df(self) -> None:
        assert (
            _one(_capture(raw_rows=1000, clean_rows=1000), "step_chain").outcome is held
        )

    def test_no_step_breaks_when_rows_changed(self) -> None:
        result = _one(_capture(raw_rows=1000, clean_rows=900), "step_chain")
        assert result.outcome is broken
        assert result.observed == {"steps": 0, "gaps": 1}

    def test_another_table_chains_on_its_own(self) -> None:
        capture = _capture(
            _step(1000, 900),
            _step(50, 40, table="branches"),
            _step(40, 40, table="branches"),
        )
        assert _one(capture, "step_chain").outcome is held
        capture = _capture(
            _step(1000, 900),
            _step(50, 40, table="branches"),
            _step(30, 30, table="branches"),
        )
        assert _one(capture, "step_chain").outcome is broken

    def test_steps_of_the_analysis_cell_are_not_chained(self) -> None:
        # Two subsets of df_clean, each from all of its rows.
        capture = _capture(
            _step(1000, 900),
            _step(900, 300, cell="analysis"),
            _step(900, 600, cell="analysis"),
            clean_rows=900,
        )
        assert _one(capture, "step_chain").outcome is held

    @pytest.mark.parametrize(("raw", "clean"), [(None, 900), (1000, None)])
    def test_rows_of_a_table_not_known_are_not_checkable(
        self, raw: int | None, clean: int | None
    ) -> None:
        capture = RunCapture(steps=[_step(1000, 900)], raw_rows=raw, clean_rows=clean)
        assert _one(capture, "step_chain").outcome is not_checkable


class TestAStepAddsRowsOnlyWhenDeclared:
    def test_a_step_that_adds_rows_unsaid_breaks(self) -> None:
        result = _one(_capture(_step(1000, 1200)), "rows_grow_when_declared")
        assert result.outcome is broken
        assert result.observed == {"grown": 1, "undeclared": 1}

    def test_a_step_that_says_it_adds_rows_holds(self) -> None:
        result = _one(
            _capture(_step(1000, 1200, expands=True)), "rows_grow_when_declared"
        )
        assert result.outcome is held
        assert result.observed == {"grown": 1, "undeclared": 0}

    def test_a_step_of_any_table_and_cell_counts(self) -> None:
        capture = _capture(
            _step(1000, 1000),
            _step(10, 20, table="branches"),
            _step(5, 6, cell="analysis"),
        )
        assert _one(capture, "rows_grow_when_declared").observed == {
            "grown": 2,
            "undeclared": 2,
        }

    def test_steps_that_add_no_rows_hold(self) -> None:
        assert (
            _one(_capture(_step(1000, 900)), "rows_grow_when_declared").outcome is held
        )


def _join(expect: str, left: int = 0, right: int = 0) -> JoinRecord:
    return JoinRecord.model_validate(
        {
            "expect": expect,
            "rows_left": 100,
            "rows_after": 100,
            "duplicated_left_keys": left,
            "duplicated_right_keys": right,
        }
    )


class TestAJoinIsAsExpected:
    @pytest.mark.parametrize(
        ("join", "outcome"),
        [
            (_join("1:1"), held),
            (_join("1:1", right=2), broken),
            (_join("1:1", left=2), broken),
            (_join("m:1", left=5), held),
            (_join("m:1", right=2), broken),
            (_join("m:m", left=5, right=5), held),
        ],
    )
    def test_the_duplicated_keys_meet_the_expectation(
        self, join: JoinRecord, outcome: InvariantOutcome
    ) -> None:
        result = _one(_capture(joins=[join]), "join_expectation")
        assert result.outcome is outcome

    def test_each_join_that_misses_is_counted(self) -> None:
        joins = [_join("1:1", right=2), _join("m:1"), _join("m:1", right=4)]
        assert _one(_capture(joins=joins), "join_expectation").observed == {
            "joins": 3,
            "unexpected_duplicates": 2,
        }

    def test_no_join_holds(self) -> None:
        result = _one(_capture(), "join_expectation")
        assert result.outcome is held
        assert result.observed == {"joins": 0, "unexpected_duplicates": 0}
