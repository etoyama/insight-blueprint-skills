"""The material of a metric's value (Epic 41, ADR-0101).

A verdict may hold, next to the value of a metric, the figures it was computed
from. A check that reads the figures can compute the value again and compare it
with the one the verdict states. The kinds of aggregation listed here are the
ones it can compute again; any other aggregation is written as free text in the
design and carries no material.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

# A figure of the material: a real number (no bool, NaN or inf).
_Figure = Annotated[float, Field(strict=True, allow_inf_nan=False)]


class Aggregation(StrEnum):
    """A kind of aggregation whose value can be computed again from its material.

    A metric of a design names one of these in ``aggregation``, spelled as is,
    when its verdict is to be computed again.
    """

    ratio = "ratio"  # value = numerator / denominator
    mean = "mean"  # value = total / count
    sum = "sum"  # value = total
    count = "count"  # value = count


# The fields each kind needs. A field a kind does not need may be held all the
# same: a ratio may hold the count of the rows it was computed over.
NEEDED_FIELDS: dict[Aggregation, tuple[str, ...]] = {
    Aggregation.ratio: ("numerator", "denominator"),
    Aggregation.mean: ("total", "count"),
    Aggregation.sum: ("total",),
    Aggregation.count: ("count",),
}


class MetricMaterial(BaseModel):
    """The figures a metric's value was computed from."""

    model_config = ConfigDict(extra="forbid")

    aggregation: Aggregation
    numerator: _Figure | None = None
    denominator: _Figure | None = None
    total: _Figure | None = None
    count: Annotated[StrictInt, Field(ge=0)] | None = None

    @model_validator(mode="after")
    def _holds_what_its_kind_needs(self) -> Self:
        missing = [
            name
            for name in NEEDED_FIELDS[self.aggregation]
            if getattr(self, name) is None
        ]
        if missing:
            raise ValueError(
                f"a {self.aggregation.value} needs {', '.join(missing)} in its material"
            )
        return self
