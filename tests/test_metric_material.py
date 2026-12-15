"""The material a verdict's metric may hold, so a value can be computed again (Epic 41, Story 41.2)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from insight_blueprint.models.material import (
    Aggregation,
    MetricMaterial,
    denominator_of,
    figures_of,
    recomputed,
    single_denominator,
)


def test_the_four_spellings_of_a_kind_of_aggregation_are_the_contract() -> None:
    assert {a.value for a in Aggregation} == {"ratio", "mean", "sum", "count"}


class TestWhatEachKindNeeds:
    @pytest.mark.parametrize(
        "material",
        [
            {"aggregation": "ratio", "numerator": 3, "denominator": 10},
            {"aggregation": "mean", "total": 30.5, "count": 10},
            {"aggregation": "sum", "total": 30},
            {"aggregation": "count", "count": 10},
            {"aggregation": "ratio", "numerator": 0, "denominator": 0, "count": 4},
        ],
    )
    def test_the_fields_a_kind_needs_are_accepted(self, material: dict) -> None:
        held = MetricMaterial.model_validate(material)
        assert held.aggregation.value == material["aggregation"]
        for name, figure in material.items():
            if name != "aggregation":
                assert getattr(held, name) == figure

    @pytest.mark.parametrize(
        ("material", "missing"),
        [
            ({"aggregation": "ratio", "numerator": 3}, "denominator"),
            ({"aggregation": "ratio", "denominator": 3}, "numerator"),
            ({"aggregation": "mean", "total": 3}, "count"),
            ({"aggregation": "mean", "count": 3}, "total"),
            ({"aggregation": "sum"}, "total"),
            ({"aggregation": "count", "total": 3}, "needs count"),
        ],
    )
    def test_a_missing_field_is_refused_by_name(
        self, material: dict, missing: str
    ) -> None:
        with pytest.raises(ValidationError, match=missing):
            MetricMaterial.model_validate(material)


class TestWhatIsRefused:
    @pytest.mark.parametrize(
        "material",
        [
            {"aggregation": "median", "total": 1},
            {"aggregation": "Ratio", "numerator": 1, "denominator": 2},
            {"aggregation": "sum", "total": True},
            {"aggregation": "sum", "total": "3"},
            {"aggregation": "sum", "total": float("nan")},
            {"aggregation": "sum", "total": float("inf")},
            {"aggregation": "count", "count": -1},
            {"aggregation": "count", "count": 1.5},
            {"aggregation": "count", "count": True},
            {"aggregation": "count", "count": "3"},
            {"aggregation": "sum", "total": 1, "other": 1},
            {"total": 1},
        ],
    )
    def test_a_value_that_is_not_material_is_refused(self, material: dict) -> None:
        with pytest.raises(ValidationError):
            MetricMaterial.model_validate(material)


class TestTheFormulaOfEachKind:
    """Story 41.5: each kind computes its value and names its denominator in one table."""

    @pytest.mark.parametrize(
        ("material", "value"),
        [
            ({"aggregation": "ratio", "numerator": 3, "denominator": 4}, 0.75),
            ({"aggregation": "mean", "total": 30.0, "count": 12}, 2.5),
            ({"aggregation": "sum", "total": 30.0, "count": 12}, 30.0),
            ({"aggregation": "count", "count": 12, "total": 30.0}, 12),
            ({"aggregation": "ratio", "numerator": 0, "denominator": 0}, None),
            ({"aggregation": "mean", "total": 0, "count": 0}, None),
        ],
    )
    def test_the_value_is_computed_again(
        self, material: dict, value: float | None
    ) -> None:
        assert recomputed(MetricMaterial.model_validate(material)) == value

    @pytest.mark.parametrize(
        ("material", "denominator"),
        [
            ({"aggregation": "ratio", "numerator": 3, "denominator": 4, "count": 9}, 4),
            ({"aggregation": "mean", "total": 30.0, "count": 12}, 12),
            ({"aggregation": "count", "count": 12}, 12),
            ({"aggregation": "sum", "total": 30.0, "count": 12}, None),
        ],
    )
    def test_the_denominator_is_named_by_the_kind(
        self, material: dict, denominator: float | None
    ) -> None:
        assert denominator_of(MetricMaterial.model_validate(material)) == denominator

    @pytest.mark.parametrize(
        ("kind", "figures"),
        [
            (Aggregation.ratio, ("numerator", "denominator")),
            (Aggregation.mean, ("total", "count")),
            (Aggregation.sum, ("total",)),
            (Aggregation.count, ("count",)),
        ],
    )
    def test_the_figures_a_kind_sums_are_the_ones_it_needs(
        self, kind: Aggregation, figures: tuple[str, ...]
    ) -> None:
        assert figures_of(kind) == figures


class TestTheOneDenominatorOfTheMetrics:
    """Layers C and E read the denominator of the metrics the same way (Story 41.5)."""

    def _of(self, *materials: dict | None) -> float | None:
        return single_denominator(
            None if m is None else MetricMaterial.model_validate(m) for m in materials
        )

    def test_metrics_of_one_denominator_give_it(self) -> None:
        ratio = {"aggregation": "ratio", "numerator": 3, "denominator": 100}
        mean = {"aggregation": "mean", "total": 30.0, "count": 100}
        assert self._of(ratio, mean, None) == 100

    def test_metrics_of_two_denominators_give_none(self) -> None:
        ratio = {"aggregation": "ratio", "numerator": 3, "denominator": 1000}
        mean = {"aggregation": "mean", "total": 30.0, "count": 100}
        assert self._of(ratio, mean) is None

    def test_a_sum_names_none_and_is_left_out(self) -> None:
        ratio = {"aggregation": "ratio", "numerator": 3, "denominator": 100}
        assert self._of(ratio, {"aggregation": "sum", "total": 9.0}) == 100
        assert self._of({"aggregation": "sum", "total": 9.0}) is None
        assert self._of() is None
