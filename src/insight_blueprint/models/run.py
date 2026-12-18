"""The record of the runs of a notebook (Epic 41, ADR-0100).

A run is one execution of the notebook of a design by ``design_io run``. The
record keeps, for each run, what ran (digests), whether the invariants held and
how the notebook differs from the run the first break showed in. It holds names
and numbers only: no row, no column value, no text the notebook wrote. A
notebook imports this module, so it imports nothing of ``skills``.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime
from enum import StrEnum
from typing import Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    field_validator,
    model_validator,
)

from insight_blueprint.models.check import design_digest, file_digest
from insight_blueprint.models.common import Count, FiniteNumber


class InvariantLayer(StrEnum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"


class InvariantOutcome(StrEnum):
    held = "held"
    broken = "broken"
    not_checkable = "not_checkable"


class DiffKind(StrEnum):
    """How the notebook differs from the one of the base run."""

    F1 = "F1"
    F2 = "F2"
    F3 = "F3"
    # A difference an agent may not make: the analyst is asked.
    outside = "outside"


class ScanKind(StrEnum):
    secret = "secret"
    personal = "personal"
    connection = "connection"
    small_group = "small_group"


class RunStanding(StrEnum):
    broken = "broken"
    untouched = "untouched"
    outside = "outside"
    unexplained = "unexplained"
    primary_moved = "primary_moved"
    fixed = "fixed"


# The words of a judgment; skills/_shared/verdict_table.py::MetricJudgment is
# the same list for the code that may import skills.
Judgment = Literal["supported", "rejected", "inconclusive"]

# Unicode \w: a metric or a column may be named in Japanese.
LABEL_PATTERN = re.compile(r"[\w.:-]{1,64}")
_NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,63}")
FUNCTION_NAME_PATTERN = re.compile(r"[\w<>]{1,128}")
CELL_PATTERN = re.compile(r"[A-Za-z_]\w{0,63}")

JoinExpect = Literal["1:1", "m:1", "m:m"]
EXPECTS: tuple[JoinExpect, ...] = ("1:1", "m:1", "m:m")
# The names a step may be marked with. The list is closed: a free name could
# carry a value of a row into the record.
STEP_MARKS = frozenset({"denominator"})

# Which kinds of layer C answer for which declared keys, so that a declared
# key with no result can be told from one that was never declared.
DECLARED_KINDS: dict[str, tuple[str, ...]] = {
    "grain_unique": ("grain_keys",),
    "grain_no_missing": ("grain_keys",),
    "period_within": ("period_column", "period_start", "period_end"),
    "value_range": ("ranges",),
    "dropped_share": ("max_dropped_share",),
    "denominator_count": ("denominator_count",),
}

# The names ``InvariantResult.observed`` may hold. Each names the result of
# counting rows, or a share of two such counts: never a value a row holds (a
# maximum, a minimum, a key). The list is closed because the type of a number
# cannot tell a count from a value (US-1 AC 5). A story that needs another
# name adds it here, after checking that it names a count.
OBSERVED_NAMES = frozenset(
    {
        "rows",  # the rows of the table the invariant read
        "duplicated",  # the rows whose key another row also has
        "missing",  # the rows with no value where one is needed
        "out_of_range",  # the rows outside a declared period or range
        "rows_before",  # the rows before the steps that drop
        "rows_after",  # the rows after them
        "share",  # one count over another, 0 to 1
        "count",  # the denominator the notebook counted
        # Layer A counts the numbers of the verdict, never a value of one (41.4).
        "numbers",  # the numbers a metric writes that must be finite
        "non_finite",  # those that are NaN, infinite, null or no number
        "intervals",  # the whole intervals of a metric and its groups
        "reversed",  # the intervals whose lower end is above the upper
        "level_out_of_range",  # the intervals whose level is not in (0, 1)
        "value_outside",  # the confidence intervals that leave their value out
        "p_values",  # the p-values a metric and its groups write
        "p_out_of_range",  # those that are not from 0 to 1
        "sample_sizes",  # the sample sizes a primary metric and its groups write
        "not_count",  # those that are no whole number of 0 or more
        "misjudged",  # the judgments that disagree with the lines or the direction
        # Layer B counts calls in the code of the notebook (41.4).
        "joins",  # the merge calls
        "unvalidated",  # the merges that pass no validate of one side
        "expanding_steps",  # the steps that say they add rows
        "without_expansion",  # those whose function holds no join, explode or concat
        "try_blocks",  # the try statements from data_prep to verdict
        "untracked_drops",  # the calls that drop rows outside tracked_pipe
        "random_calls",  # the calls that draw random numbers
        "unseeded",  # those that pass no seed
        "dropped",  # the rows the steps dropped
        # Layer B counts the step records and joins the closing call hands over (41.5).
        "steps",  # the steps chained from raw_df to df_clean, and of the other tables
        "gaps",  # the places where a step does not start at the rows before it
        "grown",  # the steps that added rows
        "undeclared",  # those that did not say they would
        "unexpected_duplicates",  # the joins whose keys repeat where expect forbids
        # Layer E counts the rows of a primary metric that hold a material (41.5).
        "materials",  # the metric and its groups that write a material
        "unreadable",  # those whose material is no material of the contract
        "mismatched",  # those whose value is not the one the material gives
        "aggregation_differs",  # those of another kind than the design names
        "aggregation_unchecked",  # those the design names no kind of the four for
        "groups",  # the groups whose figures add up to the whole
        "sums_off",  # the figures whose sum over the groups is not the whole's
        "denominator_off",  # 1 when the denominator is not the rows of the marked step
        # Layer D counts the parts of the verdict a run again wrote otherwise (41.10).
        "metrics_moved",  # the metrics of the verdict whose entry is not the same
        "parts_moved",  # the other keys of the verdict whose value is not the same
        # Layer D: 1 when the run again wrote no verdict that parses.
        "verdict_unread",
    }
)


def safe_label(text: object) -> str:
    """*text* when it fits ``LABEL_PATTERN``, else "".

    A label is a name from the design or the data, never a value of a row.
    """
    if isinstance(text, str) and LABEL_PATTERN.fullmatch(text):
        return text
    return ""


class InvariantResult(BaseModel):
    """What one invariant of a run said. It holds no value of a row."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    layer: InvariantLayer
    kind: str
    label: str = ""
    outcome: InvariantOutcome
    observed: dict[str, StrictInt | FiniteNumber] = {}

    @field_validator("kind")
    @classmethod
    def _kind_is_a_name(cls, kind: str) -> str:
        if not _NAME_PATTERN.fullmatch(kind):
            raise ValueError(f"kind: '{kind}' is not a name like grain_unique")
        return kind

    @field_validator("label")
    @classmethod
    def _label_fits(cls, label: str) -> str:
        if label and not LABEL_PATTERN.fullmatch(label):
            raise ValueError("label: a name of 1 to 64 characters, no spaces")
        return label

    @field_validator("observed")
    @classmethod
    def _observed_is_numbers_by_name(
        cls, observed: dict[str, int | float]
    ) -> dict[str, int | float]:
        unknown = sorted(set(observed) - OBSERVED_NAMES)
        if unknown:
            raise ValueError(
                f"observed: {unknown} is not in OBSERVED_NAMES (counts only)"
            )
        return observed


class PrimarySnapshot(BaseModel):
    """What the verdict said of one primary metric."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    value: FiniteNumber | None = None
    judgment: Judgment | None = None
    sample_size: StrictInt | None = None


class ScanCount(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: ScanKind
    count: Count


class RunRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    number: int = Field(ge=1)
    notebook_digest: str
    # None: the run wrote no verdict.
    verdict_digest: str | None
    design_digest: str
    # Whether the notebook handed a capture over.
    closed: bool
    results: list[InvariantResult] = []
    # The run the break first showed in.
    base_run: int | None = None
    diff_from_base: list[DiffKind] = []
    after_answer: bool = False
    # One per primary metric of the design, in its order; empty without a verdict.
    primary: list[PrimarySnapshot] = []
    scan: list[ScanCount] = []
    # None: the time is not known, and the run is never read as before an answer.
    created_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _the_base_is_a_run_up_to_this_one(self) -> Self:
        if self.base_run is not None and not 1 <= self.base_run <= self.number:
            raise ValueError(f"base_run: run {self.base_run} is not a run up to this")
        order = list(DiffKind)
        places = [order.index(kind) for kind in self.diff_from_base]
        if places != sorted(set(places)):
            raise ValueError("diff_from_base: each kind once, in the order of DiffKind")
        if self.diff_from_base and self.base_run in (None, self.number):
            raise ValueError("diff_from_base: a diff needs a base that is another run")
        return self

    def broken(self) -> list[InvariantResult]:
        return [r for r in self.results if r.outcome is InvariantOutcome.broken]


def primary_moved(base: RunRecord, latest: RunRecord) -> bool:
    """Whether a fix moved what the verdict says of a primary metric (US-2 AC 4).

    A value that differs alone does not count: fixing a join changes numbers.
    Runs that cannot be compared count as moved, so the fix is not kept.
    """
    if base.verdict_digest is None or latest.verdict_digest is None:
        return True
    if len(base.primary) != len(latest.primary):
        return True
    return any(
        before.judgment is None
        or before.judgment != after.judgment
        or (before.sample_size is not None and before.sample_size != after.sample_size)
        for before, after in zip(base.primary, latest.primary, strict=True)
    )


class RunLog(BaseModel):
    """The runs of one design, oldest first. A run is only ever added."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    design_id: str
    runs: list[RunRecord] = []

    @model_validator(mode="after")
    def _the_runs_are_numbered_in_order(self) -> Self:
        for index, run in enumerate(self.runs):
            if run.number != index + 1:
                raise ValueError(
                    f"runs: the run at place {index + 1} is numbered {run.number}"
                )
        return self

    def latest(self) -> RunRecord | None:
        return self.runs[-1] if self.runs else None

    def run(self, number: int) -> RunRecord:
        if not 1 <= number <= len(self.runs):
            raise ValueError(f"no run {number}")
        return self.runs[number - 1]

    def is_current(
        self,
        *,
        verdict: bytes | None,
        notebook: bytes | None,
        design: Mapping[str, object],
    ) -> bool:
        """Whether the files as they are now are the ones the latest run ran.

        A notebook that is not there is never current: there is nothing it ran.
        By keyword only: ``DesignCheck.is_current`` takes the same three in
        another order.
        """
        latest = self.latest()
        return (
            self.runs_code(notebook=notebook, design=design)
            and latest is not None
            and latest.verdict_digest
            == (None if verdict is None else file_digest(verdict))
        )

    def runs_code(
        self, *, notebook: bytes | None, design: Mapping[str, object]
    ) -> bool:
        """Whether the latest run ran the notebook and the design as they are now."""
        latest = self.latest()
        if latest is None or notebook is None:
            return False
        return latest.notebook_digest == file_digest(
            notebook
        ) and latest.design_digest == design_digest(design)

    def broken(self) -> list[InvariantResult]:
        latest = self.latest()
        return latest.broken() if latest else []

    def standing(self) -> RunStanding | None:
        """How the latest run stands against the run the first break showed in."""
        latest = self.latest()
        if latest is None:
            return None
        if latest.broken():
            return RunStanding.broken
        if latest.base_run is None:
            return RunStanding.untouched
        if DiffKind.outside in latest.diff_from_base:
            return RunStanding.outside
        if not latest.diff_from_base:
            # The same notebook and design, yet the break is gone.
            return RunStanding.unexplained
        if primary_moved(self.run(latest.base_run), latest):
            return RunStanding.primary_moved
        return RunStanding.fixed

    def appended(
        self,
        *,
        notebook_digest: str,
        verdict_digest: str | None,
        design_digest: str,
        closed: bool,
        results: Sequence[InvariantResult],
        primary: Sequence[PrimarySnapshot],
        scan: Sequence[ScanCount],
        after_answer: bool,
        diff: Callable[[RunRecord], Iterable[DiffKind]],
        created_at: datetime | None = None,
    ) -> RunLog:
        """A log with one more run; the earlier runs are never changed.

        The base run is the first that showed a break and wrote its verdict: a
        run that stopped before its verdict gave the analyst no number to
        keep, so the agent is still writing the notebook. A later run keeps it
        until the analyst answers (*after_answer*); a break after an answer is
        a new base. *diff* tells the kinds of difference of the notebook from
        the base notebook, and is asked only when the notebooks differ.
        """
        number = len(self.runs) + 1
        latest = self.latest()
        # A break of layer D is no base: no agent fixes it, and the run again
        # of the next check finds it again (ADR-0104).
        broke = any(
            r.outcome is InvariantOutcome.broken and r.layer is not InvariantLayer.D
            for r in results
        )
        if latest is not None and latest.base_run is not None and not after_answer:
            base_run: int | None = latest.base_run
        else:
            base_run = number if broke and verdict_digest is not None else None
        kinds: set[DiffKind] = set()
        if base_run is not None and base_run != number:
            base = self.run(base_run)
            if notebook_digest != base.notebook_digest:
                kinds.update(diff(base))
            if design_digest != base.design_digest:
                kinds.add(DiffKind.outside)
        run = RunRecord(
            number=number,
            notebook_digest=notebook_digest,
            verdict_digest=verdict_digest,
            design_digest=design_digest,
            closed=closed,
            results=list(results),
            base_run=base_run,
            diff_from_base=sorted(kinds, key=list(DiffKind).index),
            after_answer=after_answer,
            primary=list(primary),
            scan=list(scan),
            created_at=created_at,
        )
        return RunLog(design_id=self.design_id, runs=[*self.runs, run])


class CapturedStep(BaseModel):
    """A step as the command reads it: counts and names, no reason, no time."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rows_before: Count
    rows_after: Count
    function_name: str = ""
    # The ``# %% name`` cell the step ran in.
    cell: str = ""
    # "" is the main table.
    table: str = ""
    # The step declared that it may add rows.
    expands: bool = False
    mark: str = ""

    @field_validator("function_name")
    @classmethod
    def _function_name_fits(cls, name: str) -> str:
        if name and not FUNCTION_NAME_PATTERN.fullmatch(name):
            raise ValueError("function_name: letters, digits, _, < and > only")
        return name

    @field_validator("cell")
    @classmethod
    def _cell_is_a_name(cls, cell: str) -> str:
        if cell and not CELL_PATTERN.fullmatch(cell):
            raise ValueError("cell: a name like data_prep")
        return cell

    @field_validator("table")
    @classmethod
    def _table_fits(cls, table: str) -> str:
        if table and not LABEL_PATTERN.fullmatch(table):
            raise ValueError("table: a name of 1 to 64 characters, no spaces")
        return table

    @field_validator("mark")
    @classmethod
    def _mark_is_listed(cls, mark: str) -> str:
        if mark and mark not in STEP_MARKS:
            raise ValueError(f"mark: '{mark}' is not in STEP_MARKS")
        return mark


# The cells of the contract that run after df_clean is made. A step of any
# other cell counts as a step that made df_clean, so a notebook cannot drop
# rows unseen by naming a cell of its own.
_CELLS_AFTER_CLEAN = frozenset({"analysis", "viz", "verdict", "lineage"})
# The cells that run until raw_df is made.
_CELLS_UNTIL_RAW = frozenset({"imports", "data_load"})


def steps_from_raw_to_clean(
    steps: Sequence[CapturedStep], raw_rows: int
) -> list[CapturedStep]:
    """The steps of the main table that ran on raw_df and made df_clean.

    Layer C counts the rows they drop and layer B chains their rows, so both
    read the same steps (Story 41.5).

    A step of the cells until raw_df made raw_df itself (a filter at load),
    so its rows are not rows of raw_df: those steps count only from the first
    one that starts at the rows of raw_df, which ran after raw_df was made.
    """
    out: list[CapturedStep] = []
    on_raw = False
    for step in steps:
        if step.table or step.cell in _CELLS_AFTER_CLEAN:
            continue
        if step.cell in _CELLS_UNTIL_RAW and not on_raw:
            if step.rows_before != raw_rows:
                continue
            on_raw = True
        out.append(step)
    return out


class JoinRecord(BaseModel):
    """What one join of the notebook counted."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    expect: JoinExpect
    rows_left: Count
    rows_after: Count
    # The rows of a table whose key another row of it also has.
    duplicated_left_keys: Count
    duplicated_right_keys: Count


class RunCapture(BaseModel):
    """What the closing call of a notebook hands to the command."""

    model_config = ConfigDict(extra="forbid")

    steps: list[CapturedStep] = []
    joins: list[JoinRecord] = []
    declared: list[InvariantResult] = []  # the results of layer C
    raw_rows: Count | None = None
    # len(df_clean): layer B compares it with the last step of data_prep.
    clean_rows: Count | None = None
    hypothesis_direction: Judgment | None = None

    @model_validator(mode="after")
    def _the_notebook_answers_for_layer_c_only(self) -> Self:
        # The command evaluates the other layers itself, from files the
        # notebook cannot speak for.
        if any(r.layer is not InvariantLayer.C for r in self.declared):
            raise ValueError("declared: a notebook hands over results of layer C only")
        return self
