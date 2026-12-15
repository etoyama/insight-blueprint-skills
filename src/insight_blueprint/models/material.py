"""The material of a metric's value (Epic 41, ADR-0101).

A verdict may hold, next to the value of a metric, the figures it was computed
from. A check that reads the figures can compute the value again and compare it
with the one the verdict states. The kinds of aggregation listed here are the
ones it can compute again; any other aggregation is written as free text in the
design and carries no material.
"""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

from insight_blueprint.models.common import Count, FiniteNumber


class Aggregation(StrEnum):
    """A kind of aggregation whose value can be computed again from its material.

    A metric of a design names one of these in ``aggregation``, spelled as is,
    when its verdict is to be computed again.
    """

    ratio = "ratio"  # value = numerator / denominator
    mean = "mean"  # value = total / count
    sum = "sum"  # value = total
    count = "count"  # value = count


class MetricMaterial(BaseModel):
    """The figures a metric's value was computed from."""

    model_config = ConfigDict(extra="forbid")

    aggregation: Aggregation
    numerator: FiniteNumber | None = None
    denominator: FiniteNumber | None = None
    total: FiniteNumber | None = None
    count: Count | None = None

    @model_validator(mode="after")
    def _holds_what_its_kind_needs(self) -> Self:
        missing = [
            name for name in figures_of(self.aggregation) if getattr(self, name) is None
        ]
        if missing:
            raise ValueError(
                f"a {self.aggregation.value} needs {', '.join(missing)} in its material"
            )
        return self


def _over(dividend: float, divisor: float) -> float | None:
    # A share of nothing has no value: a group of no rows states none.
    return dividend / divisor if divisor else None


# Each kind: the fields it needs (a group's figures add up to the whole's in
# each), how its value is computed again, and the field that counts the rows
# of its denominator (None when none does). MetricMaterial asserts the fields
# held before a formula reads them.
_Formula = tuple[
    tuple[str, ...], Callable[["MetricMaterial"], float | None], str | None
]
_FORMULAS: dict[Aggregation, _Formula] = {
    Aggregation.ratio: (
        ("numerator", "denominator"),
        lambda m: _over(m.numerator or 0.0, m.denominator or 0.0),
        "denominator",
    ),
    Aggregation.mean: (
        ("total", "count"),
        lambda m: _over(m.total or 0.0, m.count or 0),
        "count",
    ),
    Aggregation.sum: (("total",), lambda m: m.total, None),
    Aggregation.count: (("count",), lambda m: m.count, "count"),
}


def figures_of(kind: Aggregation) -> tuple[str, ...]:
    """The fields a material of *kind* must hold."""
    return _FORMULAS[kind][0]


def recomputed(material: MetricMaterial) -> float | None:
    """The value *material* gives; None when it divides by 0."""
    return _FORMULAS[material.aggregation][1](material)


def denominator_of(material: MetricMaterial) -> float | None:
    """The figure that counts the rows of the denominator; None for a sum."""
    name = _FORMULAS[material.aggregation][2]
    return None if name is None else getattr(material, name)
