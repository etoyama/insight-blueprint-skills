"""Layer A: what the verdict says of itself (Epic 41, Story 41.4).

The verdict is read as ``notebook_files.parse_verdict`` reads it, so a number
keeps the text the notebook wrote, NaN included.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.run import (
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    RunCapture,
)
from skills._shared.invariants import evaluate
from skills._shared.notebook_files import parse_verdict

held, broken, not_checkable = (
    InvariantOutcome.held,
    InvariantOutcome.broken,
    InvariantOutcome.not_checkable,
)


def _design(*metrics: dict[str, Any]) -> AnalysisDesign:
    return AnalysisDesign.model_validate(
        {
            "id": "LIB-H01",
            "title": "t",
            "hypothesis_statement": "h",
            "hypothesis_background": "b",
            "analysis_intent": "confirmatory",
            "status": "analyzing",
            "metrics": list(metrics) or [{"target": "gap"}],
            "updated_at": "2026-12-15T10:00:00+09:00",
            "analysis_started_at": "2026-12-15T10:00:00+09:00",
        }
    )


def _verdict(metrics: dict[str, Any]) -> dict[str, object]:
    # json.dumps writes NaN as NaN, as a notebook's json.dumps does.
    return parse_verdict(json.dumps({"metrics": metrics}).encode(), "v.json")


def _layer_a(
    verdict: dict[str, object] | None,
    design: AnalysisDesign | None = None,
    capture: RunCapture | None = None,
) -> list[InvariantResult]:
    results = evaluate(design or _design(), verdict, "", capture)
    return [r for r in results if r.layer is InvariantLayer.A]


def _one(
    results: list[InvariantResult], kind: str, label: str = "gap"
) -> InvariantResult:
    [result] = [r for r in results if r.kind == kind and r.label == label]
    return result


PRIMARY = {
    "value": 1.4,
    "support_line": 2.0,
    "reject_line": 1.0,
    "judgment": "inconclusive",
    "p_value": 0.01,
    "interval": {"kind": "confidence", "level": 0.95, "lower": 0.9, "upper": 1.9},
    "sample_size": 1200,
}


def test_a_sound_primary_metric_holds_every_invariant_of_layer_a() -> None:
    results = _layer_a(
        _verdict({"gap": PRIMARY}),
        capture=RunCapture(hypothesis_direction="inconclusive"),
    )
    assert {r.kind for r in results} == {
        "finite_values",
        "interval_bounds",
        "p_value_range",
        "judgment_between_lines",
        "hypothesis_direction",
        "sample_size_integer",
    }
    assert all(r.outcome is held for r in results), results


def test_the_results_are_the_same_however_often_a_run_is_evaluated() -> None:
    verdict = _verdict({"gap": {**PRIMARY, "value": float("nan")}})
    assert _layer_a(verdict) == _layer_a(verdict)


def test_without_a_verdict_every_invariant_of_layer_a_is_not_checkable() -> None:
    results = _layer_a(None)
    assert results
    assert all(r.outcome is not_checkable for r in results)
    assert all(r.observed == {} for r in results)


def test_a_metric_of_the_design_the_verdict_does_not_name_is_not_checkable() -> None:
    results = _layer_a(_verdict({"other": PRIMARY}))
    assert {r.outcome for r in results} == {not_checkable}


# --- finite_values -----------------------------------------------------------


def test_a_nan_value_breaks_finite_values_and_counts_it() -> None:
    result = _one(
        _layer_a(_verdict({"gap": {**PRIMARY, "value": float("nan")}})), "finite_values"
    )
    assert result.outcome is broken
    assert result.observed == {"numbers": 5, "non_finite": 1}


@pytest.mark.parametrize("key", ["support_line", "reject_line"])
def test_an_infinite_line_breaks_finite_values(key: str) -> None:
    verdict = _verdict({"gap": {**PRIMARY, key: float("inf")}})
    assert _one(_layer_a(verdict), "finite_values").outcome is broken


def test_a_null_value_and_a_text_value_are_not_finite() -> None:
    verdict = _verdict(
        {"gap": {"value": None, "threshold": "0.5"}},
    )
    result = _one(_layer_a(verdict), "finite_values")
    assert result.observed == {"numbers": 2, "non_finite": 2}


def test_a_nan_end_of_an_interval_breaks_finite_values() -> None:
    interval = {**PRIMARY["interval"], "upper": float("nan")}
    verdict = _verdict({"gap": {**PRIMARY, "interval": interval}})
    assert _one(_layer_a(verdict), "finite_values").outcome is broken


def test_a_group_with_no_rows_may_miss_its_value() -> None:
    groups = [
        {"group": ["main"], "value": 3.1, "sample_size": 300},
        {"group": ["annex"], "value": float("nan"), "sample_size": 0},
        {"group": ["kids"], "value": None, "sample_size": 0},
    ]
    result = _one(
        _layer_a(_verdict({"gap": {"by": ["branch"], "groups": groups}})),
        "finite_values",
    )
    assert result.outcome is held
    assert result.observed == {"numbers": 1, "non_finite": 0}


def test_a_group_with_rows_may_not_miss_its_value() -> None:
    groups = [{"group": ["annex"], "value": float("nan"), "sample_size": 12}]
    verdict = _verdict({"gap": {"by": ["branch"], "groups": groups}})
    assert _one(_layer_a(verdict), "finite_values").outcome is broken


def test_a_metric_with_no_number_to_read_is_not_checkable_for_finite_values() -> None:
    verdict = _verdict({"gap": {"note": "n"}})
    assert _one(_layer_a(verdict), "finite_values").outcome is not_checkable


# --- interval_bounds ---------------------------------------------------------


def test_reversed_ends_break_interval_bounds() -> None:
    interval = {"kind": "confidence", "level": 0.95, "lower": 1.9, "upper": 0.9}
    result = _one(
        _layer_a(_verdict({"gap": {**PRIMARY, "interval": interval}})),
        "interval_bounds",
    )
    assert result.outcome is broken
    assert result.observed == {
        "intervals": 1,
        "reversed": 1,
        "level_out_of_range": 0,
        "value_outside": 1,
    }


@pytest.mark.parametrize("level", [0, 1, 95, -0.5])
def test_a_level_that_is_no_proportion_breaks_interval_bounds(level: float) -> None:
    interval = {**PRIMARY["interval"], "level": level}
    result = _one(
        _layer_a(_verdict({"gap": {**PRIMARY, "interval": interval}})),
        "interval_bounds",
    )
    assert result.outcome is broken
    assert result.observed["level_out_of_range"] == 1


def test_a_value_outside_its_confidence_interval_breaks_interval_bounds() -> None:
    result = _one(
        _layer_a(_verdict({"gap": {**PRIMARY, "value": 2.5}})), "interval_bounds"
    )
    assert result.outcome is broken
    assert result.observed["value_outside"] == 1


@pytest.mark.parametrize("kind", ["hdi", "eti", "prediction"])
def test_a_value_outside_an_interval_of_another_kind_holds(kind: str) -> None:
    # A highest density interval of a skewed posterior may leave its mean out.
    interval = {**PRIMARY["interval"], "kind": kind}
    verdict = _verdict({"gap": {**PRIMARY, "value": 2.5, "interval": interval}})
    assert _one(_layer_a(verdict), "interval_bounds").outcome is held


def test_the_interval_of_a_group_is_checked_too() -> None:
    groups = [
        {
            "group": ["annex"],
            "value": 4.9,
            "interval": {"kind": "hdi", "level": 0.95, "lower": 5.8, "upper": 4.1},
        }
    ]
    verdict = _verdict({"gap": {"by": ["branch"], "groups": groups}})
    assert _one(_layer_a(verdict), "interval_bounds").outcome is broken


def test_a_partial_interval_is_no_interval() -> None:
    # The contract: a consumer treats a partial item as absent.
    verdict = _verdict(
        {"gap": {"value": 1.0, "interval": {"lower": 2.0, "upper": 1.0}}}
    )
    assert _one(_layer_a(verdict), "interval_bounds").outcome is not_checkable


# --- p_value_range -----------------------------------------------------------


@pytest.mark.parametrize("p", [1.5, -0.01, float("nan")])
def test_a_p_value_outside_zero_to_one_breaks_p_value_range(p: float) -> None:
    result = _one(
        _layer_a(_verdict({"gap": {**PRIMARY, "p_value": p}})), "p_value_range"
    )
    assert result.outcome is broken
    assert result.observed == {"p_values": 1, "p_out_of_range": 1}


@pytest.mark.parametrize("p", [0, 1, 0.5])
def test_a_p_value_from_zero_to_one_holds(p: float) -> None:
    result = _one(
        _layer_a(_verdict({"gap": {**PRIMARY, "p_value": p}})), "p_value_range"
    )
    assert result.outcome is held


def test_a_metric_with_no_p_value_is_not_checkable_for_p_value_range() -> None:
    verdict = _verdict({"gap": {"value": 1.0}})
    assert _one(_layer_a(verdict), "p_value_range").outcome is not_checkable


# --- judgment_between_lines --------------------------------------------------


@pytest.mark.parametrize("lines", [(2.0, 1.0), (1.0, 2.0)])
def test_a_value_between_the_lines_must_be_inconclusive(
    lines: tuple[float, float],
) -> None:
    support, reject = lines
    metric = {
        **PRIMARY,
        "support_line": support,
        "reject_line": reject,
        "judgment": "supported",
    }
    result = _one(_layer_a(_verdict({"gap": metric})), "judgment_between_lines")
    assert result.outcome is broken


@pytest.mark.parametrize("value", [1.0, 2.0, 2.5, 0.5])
def test_a_value_on_or_beyond_a_line_is_not_judged_here(value: float) -> None:
    # Which way a line points stays in the comparison, which no code reads.
    metric = {**PRIMARY, "value": value, "judgment": "supported"}
    result = _one(_layer_a(_verdict({"gap": metric})), "judgment_between_lines")
    assert result.outcome is held


def test_a_criterion_of_one_line_is_not_checkable_for_judgment_between_lines() -> None:
    metric = {k: v for k, v in PRIMARY.items() if k != "reject_line"}
    result = _one(_layer_a(_verdict({"gap": metric})), "judgment_between_lines")
    assert result.outcome is not_checkable


def test_judgment_between_lines_is_only_for_a_primary_metric() -> None:
    design = _design({"target": "gap"}, {"target": "rate", "tier": "secondary"})
    results = _layer_a(_verdict({"gap": PRIMARY, "rate": PRIMARY}), design)
    assert [r.label for r in results if r.kind == "judgment_between_lines"] == ["gap"]


# --- hypothesis_direction ----------------------------------------------------


def test_a_direction_that_disagrees_with_the_primary_judgment_breaks() -> None:
    capture = RunCapture(hypothesis_direction="supported")
    result = _one(
        _layer_a(_verdict({"gap": PRIMARY}), capture=capture), "hypothesis_direction"
    )
    assert result.outcome is broken


def test_without_a_capture_the_direction_is_not_checkable() -> None:
    result = _one(_layer_a(_verdict({"gap": PRIMARY})), "hypothesis_direction")
    assert result.outcome is not_checkable


def test_a_capture_without_a_direction_is_not_checkable() -> None:
    result = _one(
        _layer_a(_verdict({"gap": PRIMARY}), capture=RunCapture()),
        "hypothesis_direction",
    )
    assert result.outcome is not_checkable


def test_a_primary_metric_without_a_judgment_is_not_checkable_for_the_direction() -> (
    None
):
    metric = {k: v for k, v in PRIMARY.items() if k != "judgment"}
    capture = RunCapture(hypothesis_direction="supported")
    result = _one(
        _layer_a(_verdict({"gap": metric}), capture=capture), "hypothesis_direction"
    )
    assert result.outcome is not_checkable


# --- sample_size_integer -----------------------------------------------------


@pytest.mark.parametrize("size", [1200.5, 1200.0, -3, "1200", True])
def test_a_sample_size_that_is_no_count_breaks(size: object) -> None:
    result = _one(
        _layer_a(_verdict({"gap": {**PRIMARY, "sample_size": size}})),
        "sample_size_integer",
    )
    assert result.outcome is broken
    assert result.observed == {"sample_sizes": 1, "not_count": 1}


def test_a_primary_metric_without_a_sample_size_is_not_checkable() -> None:
    metric = {k: v for k, v in PRIMARY.items() if k != "sample_size"}
    result = _one(_layer_a(_verdict({"gap": metric})), "sample_size_integer")
    assert result.outcome is not_checkable


def test_the_sample_size_of_each_group_of_a_primary_metric_is_read() -> None:
    groups = [
        {"group": ["main"], "value": 3.1, "sample_size": 300},
        {"group": ["annex"], "value": 4.9, "sample_size": 12.5},
    ]
    verdict = _verdict({"gap": {"by": ["branch"], "groups": groups}})
    result = _one(_layer_a(verdict), "sample_size_integer")
    assert result.outcome is broken
    assert result.observed == {"sample_sizes": 2, "not_count": 1}


# --- labels ------------------------------------------------------------------


def test_the_label_is_the_name_of_the_metric_in_the_design() -> None:
    design = _design({"target": "待ち日数"})
    results = _layer_a(_verdict({"待ち日数": PRIMARY}), design)
    assert {r.label for r in results} == {"待ち日数"}


def test_no_name_a_group_of_the_verdict_holds_becomes_a_label() -> None:
    groups = [{"group": ["annex"], "value": float("nan"), "sample_size": 12}]
    results = _layer_a(_verdict({"gap": {"by": ["branch"], "groups": groups}}))
    assert {r.label for r in results} == {"gap"}


def test_a_metric_whose_name_is_no_label_gets_an_empty_label() -> None:
    design = _design({"target": "wait days"})
    results = _layer_a(_verdict({"wait days": PRIMARY}), design)
    assert {r.label for r in results} == {""}


@pytest.mark.parametrize("judgment", [["supported"], {"a": 1}])
def test_a_judgment_that_is_no_word_does_not_stop_the_run(judgment: object) -> None:
    capture = RunCapture(hypothesis_direction="supported")
    results = _layer_a(
        _verdict({"gap": {**PRIMARY, "judgment": judgment}}), capture=capture
    )
    assert _one(results, "judgment_between_lines").outcome is not_checkable
    assert _one(results, "hypothesis_direction").outcome is not_checkable
