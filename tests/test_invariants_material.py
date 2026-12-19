"""Layer E: the value of a primary metric computed again from its material (Epic 41, Story 41.5).

The verdict is read as ``notebook_files.parse_verdict`` reads it, so a number
keeps the text the notebook wrote, NaN included.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.run import (
    CapturedStep,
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
            "metrics": list(metrics) or [{"target": "rate", "aggregation": "ratio"}],
            "updated_at": "2026-12-15T10:00:00+09:00",
            "analysis_started_at": "2026-12-15T10:00:00+09:00",
        }
    )


def _verdict(metrics: dict[str, Any]) -> dict[str, object]:
    # json.dumps writes NaN as NaN, as a notebook's json.dumps does.
    return parse_verdict(json.dumps({"metrics": metrics}).encode(), "v.json")


def _layer_e(
    metrics: dict[str, Any] | None,
    design: AnalysisDesign | None = None,
    capture: RunCapture | None = None,
) -> list[InvariantResult]:
    verdict = None if metrics is None else _verdict(metrics)
    results = evaluate(design or _design(), verdict, "", capture)
    return [r for r in results if r.layer is InvariantLayer.E]


def _one(
    results: list[InvariantResult], kind: str, label: str = "rate"
) -> InvariantResult:
    [result] = [r for r in results if r.kind == kind and r.label == label]
    return result


def _ratio(numerator: float, denominator: float) -> dict[str, Any]:
    return {"aggregation": "ratio", "numerator": numerator, "denominator": denominator}


def _row(value: float, numerator: float, denominator: float, **rest: Any) -> dict:
    return {"value": value, "material": _ratio(numerator, denominator), **rest}


def _capture(*marked_rows: int) -> RunCapture:
    steps = [
        CapturedStep(
            rows_before=1000, rows_after=rows, cell="data_prep", mark="denominator"
        )
        for rows in marked_rows
    ]
    return RunCapture(
        steps=steps, raw_rows=1000, clean_rows=marked_rows[-1] if marked_rows else 1000
    )


class TestTheValueAgreesWithItsMaterial:
    """US-5 AC 2: the value and the figures it was computed from agree."""

    def test_a_value_computed_from_its_material_holds(self) -> None:
        result = _one(_layer_e({"rate": _row(0.3, 30, 100)}), "material_value")
        assert result.outcome is held
        assert result.observed == {
            "materials": 1,
            "unreadable": 0,
            "mismatched": 0,
            "aggregation_differs": 0,
            "aggregation_unchecked": 0,
        }

    def test_a_mean_of_ratios_in_place_of_the_ratio_of_sums_breaks(self) -> None:
        # Each group's ratio averaged (0.5 + 0.1) / 2 = 0.3, not 60 / 300 = 0.2.
        result = _one(_layer_e({"rate": _row(0.3, 60, 300)}), "material_value")
        assert result.outcome is broken
        assert result.observed["mismatched"] == 1

    def test_a_difference_of_float_rounding_holds(self) -> None:
        metric = {"value": 0.3, "material": {"aggregation": "sum", "total": 0.1 + 0.2}}
        design = _design({"target": "rate", "aggregation": "sum"})
        assert (
            _one(_layer_e({"rate": metric}, design), "material_value").outcome is held
        )

    def test_a_rounded_value_breaks(self) -> None:
        # The contract asks for the value as computed: a rounded one is another number.
        result = _one(_layer_e({"rate": _row(0.333, 1, 3)}), "material_value")
        assert result.outcome is broken

    @pytest.mark.parametrize(
        ("aggregation", "material", "value"),
        [
            ("mean", {"aggregation": "mean", "total": 30.0, "count": 12}, 2.5),
            ("sum", {"aggregation": "sum", "total": 30.0}, 30.0),
            ("count", {"aggregation": "count", "count": 12}, 12),
        ],
    )
    def test_each_kind_is_computed_by_its_formula(
        self, aggregation: str, material: dict, value: float
    ) -> None:
        design = _design({"target": "rate", "aggregation": aggregation})
        metric = {"value": value, "material": material}
        assert (
            _one(_layer_e({"rate": metric}, design), "material_value").outcome is held
        )
        metric = {"value": value + 1, "material": material}
        assert (
            _one(_layer_e({"rate": metric}, design), "material_value").outcome is broken
        )

    def test_a_count_is_equal_or_not_at_all(self) -> None:
        design = _design({"target": "rate", "aggregation": "count"})
        metric = {
            "value": 12.0000000001,
            "material": {"aggregation": "count", "count": 12},
        }
        result = _one(_layer_e({"rate": metric}, design), "material_value")
        assert result.outcome is broken

    def test_each_group_is_computed_again_and_counted(self) -> None:
        metric = {
            "by": ["branch"],
            "material": _ratio(60, 300),
            "groups": [
                _row(0.5, 50, 100, group=["a"]),
                _row(0.9, 10, 200, group=["b"]),  # 10 / 200 is 0.05
            ],
        }
        result = _one(_layer_e({"rate": metric}), "material_value")
        assert result.outcome is broken
        assert result.observed["materials"] == 3
        assert result.observed["mismatched"] == 1

    def test_a_ratio_over_no_rows_holds_when_it_states_no_value(self) -> None:
        metric = {
            "by": ["branch"],
            "material": _ratio(50, 100),
            "groups": [
                {"group": ["a"], "value": float("nan"), "material": _ratio(0, 0)},
                _row(0.5, 50, 100, group=["b"]),
            ],
        }
        assert _one(_layer_e({"rate": metric}), "material_value").outcome is held

    def test_a_ratio_over_no_rows_breaks_when_it_states_a_value(self) -> None:
        metric = _row(0.0, 0, 0)
        result = _one(_layer_e({"rate": metric}), "material_value")
        assert result.outcome is broken
        assert result.observed["mismatched"] == 1

    def test_a_value_left_out_beside_a_material_breaks(self) -> None:
        metric = {"material": _ratio(30, 100)}
        assert _one(_layer_e({"rate": metric}), "material_value").outcome is broken


class TestTheKindIsTheOneOfTheDesign:
    """The kind of aggregation is the design's, when the design names one of the four."""

    def test_a_material_of_another_kind_than_the_design_breaks(self) -> None:
        metric = {
            "value": 2.5,
            "material": {"aggregation": "mean", "total": 30.0, "count": 12},
        }
        result = _one(
            _layer_e({"rate": metric}), "material_value"
        )  # the design says ratio
        assert result.outcome is broken
        assert result.observed["aggregation_differs"] == 1

    @pytest.mark.parametrize("aggregation", ["", "平均", "Ratio", "median"])
    def test_a_design_of_free_text_is_computed_by_the_material_and_says_so(
        self, aggregation: str
    ) -> None:
        design = _design({"target": "rate", "aggregation": aggregation})
        result = _one(_layer_e({"rate": _row(0.3, 30, 100)}, design), "material_value")
        assert result.outcome is held
        assert result.observed["aggregation_unchecked"] == 1
        assert result.observed["aggregation_differs"] == 0


class TestAMaterialThatCannotBeRead:
    @pytest.mark.parametrize(
        "material",
        [
            {"aggregation": "ratio", "numerator": 30},
            {"aggregation": "ratio", "numerator": "30", "denominator": 100},
            {"aggregation": "count", "count": 12.0},
            {"aggregation": "median", "total": 3},
            {"aggregation": "ratio", "numerator": float("nan"), "denominator": 100},
            [30, 100],
        ],
    )
    def test_a_material_written_but_not_readable_breaks(self, material: object) -> None:
        result = _one(
            _layer_e({"rate": {"value": 0.3, "material": material}}), "material_value"
        )
        assert result.outcome is broken
        assert result.observed["unreadable"] == 1
        assert result.observed["materials"] == 1


class TestANumberTooLargeToRead:
    """A verdict may write any number: none stops the run (US-1, the run is recorded)."""

    @pytest.mark.parametrize(
        "material",
        [
            '{"aggregation": "count", "count": 1' + "0" * 5000 + "}",
            '{"aggregation": "count", "count": 1' + "0" * 400 + "}",
            '{"aggregation": "mean", "total": 1.0, "count": 1' + "0" * 400 + "}",
        ],
    )
    def test_a_count_too_large_for_a_float_is_unreadable(self, material: str) -> None:
        # Written by hand: json.dumps refuses more than 4300 digits.
        raw = '{"metrics": {"rate": {"value": 1.5, "material": ' + material + "}}}"
        verdict = parse_verdict(raw.encode(), "v.json")
        results = [
            r
            for r in evaluate(_design(), verdict, "", _capture(100))
            if r.layer is InvariantLayer.E
        ]
        result = _one(results, "material_value")
        assert result.outcome is broken
        assert result.observed["unreadable"] == 1
        assert _one(results, "denominator_rows").outcome is not_checkable


class TestWhatIsNotChecked:
    """US-5 AC 1: a metric with no material is not checkable."""

    def test_a_metric_with_no_material_is_not_checkable(self) -> None:
        results = _layer_e({"rate": {"value": 0.3}})
        assert {r.outcome for r in results} == {not_checkable}

    def test_a_run_without_a_verdict_is_not_checkable(self) -> None:
        results = _layer_e(None)
        assert [r.kind for r in results] == [
            "material_value",
            "groups_add_up",
            "denominator_rows",
        ]
        assert {r.outcome for r in results} == {not_checkable}

    def test_only_a_primary_metric_is_checked(self) -> None:
        design = _design(
            {"target": "rate", "aggregation": "ratio"},
            {"target": "other", "tier": "secondary", "aggregation": "ratio"},
        )
        results = _layer_e(
            {"rate": _row(0.3, 30, 100), "other": _row(0.9, 30, 100)}, design
        )
        assert {r.label for r in results} == {"rate"}

    def test_a_name_of_the_verdict_is_never_a_label(self) -> None:
        metric = {
            "by": ["branch"],
            "material": _ratio(30, 100),
            "groups": [_row(0.3, 30, 100, group=["秘密の支店"])],
        }
        results = _layer_e({"rate": metric})
        assert {r.label for r in results} == {"rate"}


class TestTheGroupsAddUpToTheWhole:
    """US-5 AC 2: groups that split the whole add up to it."""

    def _metric(self, *groups: dict, **whole: Any) -> dict:
        # The contract's shape: a metric holds `by` and `groups`, never a
        # `value` beside them, and the whole's figures stand in its `material`.
        return {
            "by": ["branch"],
            "material": _ratio(60, 300),
            "groups": list(groups),
            **whole,
        }

    def test_groups_that_add_up_hold(self) -> None:
        metric = self._metric(
            _row(0.5, 50, 100, group=["a"]), _row(0.05, 10, 200, group=["b"])
        )
        result = _one(_layer_e({"rate": metric}), "groups_add_up")
        assert result.outcome is held
        assert result.observed == {"groups": 2, "sums_off": 0}

    def test_a_group_dropped_unseen_breaks(self) -> None:
        metric = self._metric(_row(0.5, 50, 100, group=["a"]))
        result = _one(_layer_e({"rate": metric}), "groups_add_up")
        assert result.outcome is broken
        assert result.observed == {"groups": 1, "sums_off": 2}

    def test_sample_sizes_that_do_not_add_up_break(self) -> None:
        metric = self._metric(
            _row(0.5, 50, 100, group=["a"], sample_size=100),
            _row(0.05, 10, 200, group=["b"], sample_size=150),
            sample_size=300,
        )
        result = _one(_layer_e({"rate": metric}), "groups_add_up")
        assert result.outcome is broken
        assert result.observed["sums_off"] == 1

    def test_float_sums_hold_within_rounding(self) -> None:
        design = _design({"target": "rate", "aggregation": "sum"})
        metric = self._metric(
            {
                "group": ["a"],
                "value": 0.1,
                "material": {"aggregation": "sum", "total": 0.1},
            },
            {
                "group": ["b"],
                "value": 0.2,
                "material": {"aggregation": "sum", "total": 0.2},
            },
            material={"aggregation": "sum", "total": 0.3},
        )
        assert _one(_layer_e({"rate": metric}, design), "groups_add_up").outcome is held

    @pytest.mark.parametrize(
        "metric",
        [
            # the whole writes none
            {"by": ["branch"], "groups": [_row(0.5, 50, 100, group=["a"])]},
            {
                "by": ["branch"],
                "material": _ratio(60, 300),
                "groups": [
                    _row(0.5, 50, 100, group=["a"]),
                    {"group": ["b"], "value": 0.05},
                ],
            },
            _row(0.2, 60, 300),  # no groups
            {
                "by": ["branch"],
                "material": _ratio(60, 300),
                "groups": [
                    {
                        "group": ["a"],
                        "value": 2.5,
                        "material": {"aggregation": "mean", "total": 5.0, "count": 2},
                    }
                ],
            },
        ],
    )
    def test_groups_without_material_of_the_same_kind_are_not_checkable(
        self, metric: dict
    ) -> None:
        assert (
            _one(_layer_e({"rate": metric}), "groups_add_up").outcome is not_checkable
        )


class TestAMetricMeasuredPerGroup:
    """US-5 AC 2 and 3 in the shape the contract allows: `groups` and the whole's
    `material`, and no `value` of the whole (notebook-contract)."""

    def _metric(self, *groups: dict) -> dict:
        return {"by": ["branch"], "material": _ratio(60, 300), "groups": list(groups)}

    def _split(self) -> dict:
        return self._metric(
            _row(0.5, 50, 100, group=["a"]), _row(0.05, 10, 200, group=["b"])
        )

    def test_the_whole_material_is_not_computed_into_a_value(self) -> None:
        result = _one(_layer_e({"rate": self._split()}), "material_value")
        assert result.outcome is held
        # The whole's material is read and its kind compared; only no value is
        # computed again from it.
        assert result.observed["materials"] == 3
        assert result.observed["mismatched"] == 0

    def test_groups_that_add_up_to_the_whole_hold(self) -> None:
        result = _one(_layer_e({"rate": self._split()}), "groups_add_up")
        assert result.outcome is held
        assert result.observed == {"groups": 2, "sums_off": 0}

    def test_a_group_dropped_unseen_breaks(self) -> None:
        metric = self._metric(_row(0.5, 50, 100, group=["a"]))
        result = _one(_layer_e({"rate": metric}), "groups_add_up")
        assert result.outcome is broken

    @pytest.mark.parametrize(("marked", "outcome"), [(300, held), (320, broken)])
    def test_the_denominator_of_the_whole_is_the_marked_step(
        self, marked: int, outcome: InvariantOutcome
    ) -> None:
        results = _layer_e({"rate": self._split()}, capture=_capture(marked))
        assert _one(results, "denominator_rows").outcome is outcome

    @pytest.mark.parametrize(
        ("whole", "count"),
        [
            ({"aggregation": "ratio", "numerator": "x"}, "unreadable"),
            ({"aggregation": "mean", "total": 60, "count": 300}, "aggregation_differs"),
        ],
    )
    def test_a_whole_material_written_wrong_still_breaks(
        self, whole: dict, count: str
    ) -> None:
        metric = {**self._split(), "material": whole}
        result = _one(_layer_e({"rate": metric}), "material_value")
        assert result.outcome is broken
        assert result.observed[count] == 1

    @pytest.mark.parametrize("groups", [[], "x"])
    def test_a_metric_without_a_list_of_groups_still_needs_its_value(
        self, groups: object
    ) -> None:
        metric = {"material": _ratio(60, 300), "groups": groups}
        assert _one(_layer_e({"rate": metric}), "material_value").outcome is broken

    def test_a_metric_without_groups_still_needs_its_value(self) -> None:
        metric = {"material": _ratio(60, 300)}
        assert _one(_layer_e({"rate": metric}), "material_value").outcome is broken


class TestTheDenominatorIsTheMarkedStep:
    """US-5 AC 3: the denominator of the whole is the rows of the step named denominator."""

    def test_a_denominator_equal_to_the_marked_rows_holds(self) -> None:
        result = _one(
            _layer_e({"rate": _row(0.3, 30, 100)}, capture=_capture(100)),
            "denominator_rows",
        )
        assert result.outcome is held
        assert result.observed == {
            "rows_after": 100,
            "count": 100,
            "denominator_off": 0,
        }

    def test_a_dropna_in_the_analysis_cell_breaks(self) -> None:
        # The analysis cell drops 20 rows after the marked step, outside tracked_pipe:
        # layer B reads no drop in the code of data_prep, but the material counts 80.
        result = _one(
            _layer_e({"rate": _row(0.3, 24, 80)}, capture=_capture(100)),
            "denominator_rows",
        )
        assert result.outcome is broken
        assert result.observed == {"rows_after": 100, "count": 80, "denominator_off": 1}

    def test_the_last_marked_step_is_the_denominator(self) -> None:
        result = _one(
            _layer_e({"rate": _row(0.3, 24, 80)}, capture=_capture(100, 80)),
            "denominator_rows",
        )
        assert result.outcome is held

    def test_primary_metrics_of_two_denominators_are_not_checkable(self) -> None:
        design = _design(
            {"target": "rate", "aggregation": "ratio"},
            {"target": "aov", "aggregation": "mean"},
        )
        aov = {
            "value": 2.5,
            "material": {"aggregation": "mean", "total": 250.0, "count": 100},
        }
        metrics = {"rate": _row(0.3, 300, 1000), "aov": aov}
        results = _layer_e(metrics, design, _capture(1000))
        assert _one(results, "denominator_rows").outcome is not_checkable
        assert _one(results, "denominator_rows", "aov").outcome is not_checkable

    def test_any_metric_of_another_denominator_leaves_it_unchecked(self) -> None:
        # As layer C reads it: every metric of the verdict, not the primary only.
        design = _design(
            {"target": "rate", "aggregation": "ratio"},
            {"target": "other", "tier": "secondary"},
        )
        other = {"value": 0.5, "material": _ratio(5, 10)}
        metrics = {"rate": _row(0.3, 30, 100), "other": other}
        result = _one(_layer_e(metrics, design, _capture(100)), "denominator_rows")
        assert result.outcome is not_checkable

    def test_primary_metrics_of_one_denominator_are_each_compared(self) -> None:
        design = _design(
            {"target": "rate", "aggregation": "ratio"},
            {"target": "aov", "aggregation": "mean"},
        )
        aov = {
            "value": 2.5,
            "material": {"aggregation": "mean", "total": 250.0, "count": 100},
        }
        results = _layer_e(
            {"rate": _row(0.3, 30, 100), "aov": aov}, design, _capture(100)
        )
        assert _one(results, "denominator_rows").outcome is held
        assert _one(results, "denominator_rows", "aov").outcome is held

    def test_a_mean_counts_its_rows(self) -> None:
        design = _design({"target": "rate", "aggregation": "mean"})
        metric = {
            "value": 2.5,
            "material": {"aggregation": "mean", "total": 250.0, "count": 100},
        }
        result = _one(
            _layer_e({"rate": metric}, design, _capture(100)), "denominator_rows"
        )
        assert result.outcome is held

    @pytest.mark.parametrize(
        ("metric", "capture"),
        [
            (_row(0.3, 30, 100), None),  # no closing call
            (_row(0.3, 30, 100), RunCapture(raw_rows=100, clean_rows=100)),  # no mark
            ({"value": 0.3}, _capture(100)),  # no material
            (
                {"value": 30.0, "material": {"aggregation": "sum", "total": 30.0}},
                _capture(100),
            ),
            ({"value": 0.3, "material": {"aggregation": "ratio"}}, _capture(100)),
        ],
    )
    def test_with_nothing_to_compare_it_is_not_checkable(
        self, metric: dict, capture: RunCapture | None
    ) -> None:
        result = _one(_layer_e({"rate": metric}, capture=capture), "denominator_rows")
        assert result.outcome is not_checkable
