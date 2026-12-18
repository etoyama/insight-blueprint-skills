"""The material of a metric's value (Epic 41, ADR-0101).

A verdict may hold, next to the value of a metric, the figures it was computed
from. A check that reads the figures can compute the value again and compare it
with the one the verdict states. The kinds of aggregation listed here are the
ones it can compute again; any other aggregation is written as free text in the
design and carries no material.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import StrEnum
from typing import Self, assert_never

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


# The fields each kind needs; a group's figures add up to the whole's in each.
_NEEDED_FIELDS: dict[Aggregation, tuple[str, ...]] = {
    Aggregation.ratio: ("numerator", "denominator"),
    Aggregation.mean: ("total", "count"),
    Aggregation.sum: ("total",),
    Aggregation.count: ("count",),
}
# The field that counts the rows of the denominator; a sum has none.
_DENOMINATOR_FIELD: dict[Aggregation, str] = {
    Aggregation.ratio: "denominator",
    Aggregation.mean: "count",
    Aggregation.count: "count",
}


def figures_of(kind: Aggregation) -> tuple[str, ...]:
    """The fields a material of *kind* must hold."""
    return _NEEDED_FIELDS[kind]


def recomputed(material: MetricMaterial) -> float | None:
    """The value *material* gives; None when it divides by 0.

    The fields the kind needs are held: the model refuses a material without them.
    """
    m = material
    match m.aggregation:
        case Aggregation.ratio:
            assert m.numerator is not None and m.denominator is not None
            return m.numerator / m.denominator if m.denominator else None
        case Aggregation.mean:
            assert m.total is not None and m.count is not None
            return m.total / m.count if m.count else None
        case Aggregation.sum:
            return m.total
        case Aggregation.count:
            return m.count
        case _:
            assert_never(m.aggregation)


def denominator_of(material: MetricMaterial) -> float | None:
    """The figure that counts the rows of the denominator; None for a sum."""
    name = _DENOMINATOR_FIELD.get(material.aggregation)
    return None if name is None else getattr(material, name)


def single_denominator(materials: Iterable[MetricMaterial | None]) -> float | None:
    """The denominator the metrics share; None when they name none or more than one.

    Layer C counts the denominator from it when no step is named, and layer E
    compares it with the named step: both read every metric the same way.
    """
    found = {
        number
        for material in materials
        if material is not None and (number := denominator_of(material)) is not None
    }
    return found.pop() if len(found) == 1 else None
