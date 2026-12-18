"""The record of a precheck of the data (Epic 40, ADR-0094).

A precheck tells, source by source, what the data looks like: the number of rows
and, column by column, the range, the empty values, the number of distinct
values, the values of a column that holds few, and the quartiles of a number.
Every figure is computed from one column alone. A value of a column is never
returned together with another column or with an aggregate of one, so the record
cannot hold what an analysis design answers (ADR-0094 3). ``design_io probe``
writes it, and the record lives in ``.insight/designs/{id}_precheck.yaml``.

After the probe the dialogue agent checks the design itself, in five lenses
(``SelfCheckLens``), and ``design_io self-check`` keeps the result and the
fixes it made, the value before and after, in the same record (ADR-0095 2).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal, NamedTuple, Self

from pydantic import BaseModel, ConfigDict, model_validator

from insight_blueprint.models.check import fields_digest
from insight_blueprint.models.design import AnalysisDesign

# A column that holds more distinct values than this lists none of them.
MAX_LISTED_VALUES = 12
# A text is cut here and marked with an ellipsis, so a long text is no payload.
MAX_TEXT_LENGTH = 40
ELLIPSIS = "…"
# A text column is one of numbers, and lists no values, when this share of its
# values or more reads as a number: a figure kept as a text ("N/A" among the
# numbers) is still the figure (ADR-0094 3).
NUMERIC_TEXT_SHARE = 0.5
# Seconds the probe gives the read of one local source (DuckDB, CSV) before it
# stops it, and gives ``bq`` for the query that reads a table of BigQuery. Fixed,
# not a setting: a source left unread still lets the design be handed over
# (US-3 AC 4). The words of the reason are built from these.
LOCAL_READ_SECONDS = 300
BIGQUERY_READ_SECONDS = 900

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
    # The read ran past its time, ``LOCAL_READ_SECONDS`` or
    # ``BIGQUERY_READ_SECONDS``. The command comes back all the same.
    timed_out = "timed_out"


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


class SelfCheckLens(StrEnum):
    """What the agent holds the design up against. The order is the order of the record."""

    denominator = "denominator"
    grain = "grain"
    primary_metric = "primary_metric"
    # The two lenses that read the figures of the probe.
    data_fit = "data_fit"
    census_inference = "census_inference"


# Lenses that cannot be answered without a source that was read.
NEEDS_DATA = (SelfCheckLens.data_fit, SelfCheckLens.census_inference)

# A Literal, not a class: the result is only ever compared against these words.
SelfCheckResult = Literal["agrees", "fixed", "not_checkable"]

# The keys of the data scope that say how a row is counted, not which rows: a
# fix of one under any lens but data_fit is a mismatch inside the design
# (ADR-0095 3). The declared keys that say the same in a form a machine reads
# count with them (ADR-0101).
COUNTING_KEYS = (
    "data_scope.grain",
    "data_scope.denominator",
    "data_scope.grain_keys",
    "data_scope.denominator_count",
)

# The fields of a design its digest remembers: what a self-check reads.
PRECHECKED_FIELDS = ("source_ids", "data_scope", "metrics", "methodology")


class FieldChange(BaseModel):
    """One field of the design as a fix moved it, read from the design itself."""

    model_config = ConfigDict(extra="forbid")

    # A top-level field of the design, or ``field.key`` for a key of a mapping field.
    field: str
    # JSON values as the design held them. None is an empty field, and a value that
    # is None is left out of the record and reads back as None.
    before: Any = None
    after: Any = None

    @model_validator(mode="after")
    def _a_change_moves_a_value(self) -> Self:
        if self.before == self.after:
            raise ValueError(f"{self.field}: before and after are the same value")
        return self


class SelfCheckItem(BaseModel):
    """The self-check of one lens."""

    model_config = ConfigDict(extra="forbid")

    lens: SelfCheckLens
    result: SelfCheckResult
    note: str = ""
    # What fixes under this lens moved, over every self-check of the design:
    # they are never dropped, so an item that agrees now may still hold some.
    changes: list[FieldChange] = []

    @model_validator(mode="after")
    def _a_fix_is_explained_and_holds_its_change(self) -> Self:
        if self.result == "fixed":
            if not self.note.strip():
                raise ValueError(
                    f"note: {self.lens.value} is fixed, so say what was wrong"
                )
            if not self.changes:
                raise ValueError(
                    f"changes: {self.lens.value} is fixed, so name what it changed"
                )
        if self.result == "not_checkable" and self.lens not in NEEDS_DATA:
            raise ValueError(
                f"{self.lens.value}: not_checkable is for the lenses that read the "
                "data, " + ", ".join(lens.value for lens in NEEDS_DATA)
            )
        return self


class SelfCheck(BaseModel):
    """The self-check of a design, in every lens, for the design as it is after its fixes."""

    model_config = ConfigDict(extra="forbid")

    design_digest: str
    checked_at: datetime
    items: list[SelfCheckItem]

    @model_validator(mode="after")
    def _each_lens_is_checked_once_in_order(self) -> Self:
        count = Counter(item.lens for item in self.items)
        twice = [lens.value for lens, n in count.items() if n > 1]
        if twice:
            raise ValueError(f"items: given more than once: {', '.join(twice)}")
        missing = [lens.value for lens in SelfCheckLens if lens not in count]
        if missing:
            raise ValueError(f"items: not checked: {', '.join(missing)}")
        if [item.lens for item in self.items] != list(SelfCheckLens):
            raise ValueError("items: one for each lens, in the order of the lenses")
        return self


def precheck_digest(design: Mapping[str, object]) -> str:
    """The name a self-check remembers its design by: its ``PRECHECKED_FIELDS``, hashed."""
    return fields_digest(design, PRECHECKED_FIELDS)


def _source_ids_of(design: Mapping[str, object]) -> list[str] | None:
    """The sources of *design*, each once in order; None when it does not read."""
    try:
        return list(dict.fromkeys(AnalysisDesign.model_validate(design).source_ids))
    except ValueError:  # a pydantic ValidationError is a ValueError
        return None


class DesignPrecheck(BaseModel):
    """The precheck of one design. A later one replaces it."""

    model_config = ConfigDict(extra="forbid")

    design_id: str
    probe: DataProbe
    self_check: SelfCheck | None = None

    @model_validator(mode="after")
    def _the_self_check_says_what_the_probe_allows(self) -> Self:
        check = self.self_check
        # A self-check older than the probe read an earlier one: a later probe
        # keeps it, and it is stale until it is done again.
        if check is None or check.checked_at < self.probe.probed_at:
            return self
        read = [s.not_probed is None for s in self.probe.sources]
        if not any(read):
            wrong = [
                item.lens.value
                for item in check.items
                if item.lens in NEEDS_DATA and item.result != "not_checkable"
            ]
            if wrong:
                raise ValueError(
                    f"self_check: no source was read, so {', '.join(wrong)} "
                    "is not_checkable"
                )
        elif all(read):
            wrong = [i.lens.value for i in check.items if i.result == "not_checkable"]
            if wrong:
                raise ValueError(
                    f"self_check: every source was read, so {', '.join(wrong)} "
                    "is not not_checkable"
                )
        return self

    def scope_changed(self) -> bool:
        """Whether a fix moved what the data has to hold. Never stored: read from the changes."""
        return bool(scope_changes(self))

    def reads_sources_of(self, design: Mapping[str, object]) -> bool:
        """Whether the probe read the sources *design* names now, each once, in order."""
        return self.probe.source_ids == _source_ids_of(design)

    def reading(
        self, design: Mapping[str, object]
    ) -> Literal["no_self_check", "stale", "done"]:
        """Whether the self-check is done for *design*, the file as read."""
        if not self.reads_sources_of(design):
            return "stale"
        check = self.self_check
        if check is None:
            return "no_self_check"
        if (
            check.checked_at < self.probe.probed_at
            or check.design_digest != precheck_digest(design)
        ):
            return "stale"
        return "done"


def scope_changes(precheck: DesignPrecheck) -> list[FieldChange]:
    """The fixes that moved what the data has to hold, in the order of the record.

    Every fix of ``data_fit``, and a fix of any lens to what the data has to hold
    (``changes_scope``).
    ``DesignPrecheck.scope_changed`` is whether there is one; the check before a
    hand-over shows them with their values before and after (ADR-0095 2).
    """
    if precheck.self_check is None:
        return []
    return _scope_changes_of(precheck.self_check)


def _scope_changes_of(check: SelfCheck) -> list[FieldChange]:
    return [
        change
        for item in check.items
        for change in item.changes
        if item.lens is SelfCheckLens.data_fit or changes_scope(change.field)
    ]


def changes_scope(field: str) -> bool:
    """Whether a fix of *field* changes what the data has to hold, whatever its lens.

    The sources, and the data scope but for how a row is counted. A data scope
    holds keys beyond its three (a period), and a fix of one is a fix of the scope.
    """
    if field in ("source_ids", "data_scope"):
        return True
    return field.startswith("data_scope.") and field not in COUNTING_KEYS


def precheck_json(precheck: DesignPrecheck) -> dict[str, Any]:
    """*precheck* as the record holds it and ``design_io probe`` prints it.

    An item that says no more than its result (no note, no change) is as short
    as that: four of the five lenses usually agree.
    """
    dumped = precheck.model_dump(mode="json", exclude_none=True)
    if precheck.self_check is not None:
        dumped["self_check"]["items"] = [
            {k: v for k, v in item.items() if v not in ("", [])}
            for item in dumped["self_check"]["items"]
        ]
    return dumped


class DonePrecheck(NamedTuple):
    """A precheck done for the design as it is now: the probe and the self-check of it."""

    probe: DataProbe
    self_check: SelfCheck


@dataclass(frozen=True)
class PrecheckReading:
    """Whether the precheck of one design is done for the design as it is now.

    ``design_precheck.precheck_reading`` and ``design_io.self_check_design``
    are its makers. The tree handover and the page read it from there.
    """

    design_id: str
    state: Literal["no_record", "no_self_check", "stale", "done"]
    # No record, or a probe of other sources than the design names now.
    needs_probe: bool
    # Whether a fix moved what the data has to hold; false without a record.
    scope_changed: bool
    precheck: DesignPrecheck | None
    # What was done, exactly when the state is done: what the check shows.
    done: DonePrecheck | None = None

    def __post_init__(self) -> None:
        if (self.state == "done") != (self.done is not None):
            raise ValueError(
                f"{self.design_id}: a reading holds what was done exactly when "
                "it is done"
            )


def reading_of(
    design_id: str, design: Mapping[str, object], precheck: DesignPrecheck | None
) -> PrecheckReading:
    """*precheck* read against *design*, the file as read."""
    if precheck is None:
        return PrecheckReading(design_id, "no_record", True, False, None)
    state = precheck.reading(design)
    check = precheck.self_check
    return PrecheckReading(
        design_id,
        state,
        not precheck.reads_sources_of(design),
        precheck.scope_changed(),
        precheck,
        DonePrecheck(precheck.probe, check)
        if state == "done" and check is not None
        else None,
    )


def reading_json(reading: PrecheckReading) -> dict[str, Any]:
    """*reading* as ``design_io self-check`` prints it; ``record`` is the file as it is."""
    return {
        "design_id": reading.design_id,
        "state": reading.state,
        "needs_probe": reading.needs_probe,
        "scope_changed": reading.scope_changed,
        "record": precheck_json(reading.precheck) if reading.precheck else None,
    }


def done_scope_changes(reading: PrecheckReading) -> list[FieldChange]:
    """The fixes that moved the scope, once the precheck is done; else none.

    The one rule of what a design leaves for the analyst by its precheck: the
    check before a hand-over shows these, and ``tree_io judge`` keeps them and
    refuses a design that has them when fixing the scope is not delegated
    (ADR-0095 5).
    """
    return _scope_changes_of(reading.done.self_check) if reading.done else []
