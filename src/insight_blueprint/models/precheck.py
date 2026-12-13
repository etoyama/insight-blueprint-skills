"""The record of a precheck of the data (Epic 40, ADR-0094).

A precheck tells, source by source, what the data looks like: the number of rows
and, column by column, the range, the empty values, the number of distinct
values, the values of a column that holds few, and the quartiles of a number.
Every figure is computed from one column alone. A value of a column is never
returned together with another column or with an aggregate of one, so the record
cannot hold what an analysis design answers (ADR-0094 3). ``design_io probe`` is
its only writer, and the record lives in ``.insight/designs/{id}_precheck.yaml``.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

# A column that holds more distinct values than this lists none of them.
MAX_LISTED_VALUES = 12
# A text is cut here and marked with an ellipsis, so a long text is no payload.
MAX_TEXT_LENGTH = 40
ELLIPSIS = "…"
# A text column is one of numbers, and lists no values, when this share of its
# values or more reads as a number: a figure kept as a text ("N/A" among the
# numbers) is still the figure (ADR-0094 3).
NUMERIC_TEXT_SHARE = 0.5

Scalar = bool | int | float | str


class NotProbedReason(StrEnum):
    # The shape of the connection is not one the command reads.
    unsupported = "unsupported"
    # The file, the environment variable or the table is not there, or does not open.
    unreadable = "unreadable"
    # The catalog names a file outside the project by its path. Only a variable
    # the analyst set may name one there (ADR-0096 6).
    outside_project = "outside_project"
    # The catalog names a hidden file, or one under a hidden folder: settings
    # and keys live there, not data (ADR-0096 7).
    hidden_file = "hidden_file"
    # The name of the file is not one of a CSV. Any text parses as a CSV, so a
    # file is read as one only by its name (ADR-0096 7).
    not_a_data_file = "not_a_data_file"
    # A costly source whose estimate is at or above the limit of the config
    # (ADR-0094 5, ADR-0098).
    over_limit = "over_limit"
    # A costly source whose estimate could not be had: it is not read untold.
    no_estimate = "no_estimate"
    # A BigQuery source in a project the analyst's config does not list. The
    # analyst lists projects; a catalog from elsewhere cannot (ADR-0098).
    project_not_listed = "project_not_listed"


class NotProbed(BaseModel):
    """Why a source was not read. It never names where the source lives.

    Over the limit, it holds the estimate and the limit, both in bytes, so the
    analyst can tell how far the limit is from the source.
    """

    model_config = ConfigDict(extra="forbid")

    reason: NotProbedReason
    estimate: int | None = None
    limit: int | None = None

    @model_validator(mode="after")
    def _figures_only_over_the_limit(self) -> Self:
        figures = (self.estimate, self.limit)
        if self.reason is not NotProbedReason.over_limit:
            if figures != (None, None):
                raise ValueError(f"{self.reason}: holds no estimate and no limit")
            return self
        if self.estimate is None or self.limit is None:
            raise ValueError("over_limit: holds the estimate and the limit")
        if self.estimate < 0 or self.limit < 0:
            raise ValueError("over_limit: the estimate and the limit are not negative")
        if self.estimate < self.limit:
            raise ValueError("over_limit: the estimate is at or above the limit")
        return self


class ColumnProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    min: Scalar | None = None
    max: Scalar | None = None
    nulls: int
    # None for a type that cannot be counted by value (a list, a struct, bytes).
    distinct: int | None = None
    # Only for a column that is not a number and holds few distinct values.
    values: list[Scalar] | None = None
    # Only for a number, and only when it has a value that is not null.
    quartiles: tuple[float, float, float] | None = None

    @model_validator(mode="after")
    def _the_column_says_no_more_than_its_own_figures(self) -> Self:
        if self.nulls < 0:
            raise ValueError("nulls: cannot be negative")
        if self.quartiles is not None and self.values is not None:
            # A number lists no values, however few it has: a table of one row
            # per group would show the figure of each group (ADR-0094 3).
            raise ValueError("a column holds quartiles or values, not both")
        if self.values is not None and len(self.values) > MAX_LISTED_VALUES:
            raise ValueError(f"values: more than {MAX_LISTED_VALUES} are not listed")
        # The name is data too: a file without a header gives its first row as names.
        for shown in (self.name, self.min, self.max, *(self.values or [])):
            if isinstance(shown, str) and len(shown) > MAX_TEXT_LENGTH + len(ELLIPSIS):
                raise ValueError(f"text: longer than {MAX_TEXT_LENGTH} is cut")
        return self


class SourceProbe(BaseModel):
    """What one source holds, or why it was not read."""

    model_config = ConfigDict(extra="forbid")

    source_id: str
    rows: int | None = None
    columns: list[ColumnProfile] | None = None
    not_probed: NotProbed | None = None

    @model_validator(mode="after")
    def _read_or_not_probed(self) -> Self:
        read = self.rows is not None and self.columns is not None
        half = (self.rows is None) != (self.columns is None)
        if half or read == (self.not_probed is not None):
            raise ValueError(
                f"{self.source_id}: give rows and columns, or why it was not probed"
            )
        return self


class DataProbe(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_ids: list[str]
    probed_at: datetime
    sources: list[SourceProbe]

    @model_validator(mode="after")
    def _one_probe_for_each_source_in_order(self) -> Self:
        if not self.source_ids:
            raise ValueError("source_ids: at least one source is probed")
        twice = [i for i, n in Counter(self.source_ids).items() if n > 1]
        if twice:
            raise ValueError(f"source_ids: given more than once: {', '.join(twice)}")
        if [s.source_id for s in self.sources] != self.source_ids:
            raise ValueError("sources: one probe for each of source_ids, in its order")
        return self


class DesignPrecheck(BaseModel):
    """The precheck of one design. A later one replaces it."""

    model_config = ConfigDict(extra="forbid")

    design_id: str
    probe: DataProbe
