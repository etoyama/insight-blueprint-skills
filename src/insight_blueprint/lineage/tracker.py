"""Data transformation pipeline lineage tracker."""

from __future__ import annotations

import linecache
import re
import sys
from collections.abc import Mapping, Sized
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Literal, get_args
from uuid import uuid4

from insight_blueprint.lineage import channel
from insight_blueprint.models.run import (
    EXPECTS,
    LABEL_PATTERN,
    STEP_MARKS,
    CapturedStep,
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    JoinExpect,
    JoinRecord,
    Judgment,
    RunCapture,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    import pandas as pd


@dataclass(frozen=True)
class StepRecord:
    """Recorded transformation step (immutable Value Object)."""

    step_number: int
    reason: str
    rows_before: int
    rows_after: int
    rows_delta: int
    timestamp: datetime
    function_name: str
    # The ``# %% name`` cell the step ran in; "" when it is not known.
    cell: str = ""
    # "" is the main table.
    table: str = ""
    # The step declared that it may add rows.
    expands: bool = False
    mark: str = ""


_FUNCTION_NAME = re.compile(r"[\w<>]{1,128}")
_CELL_NAME = re.compile(r"[A-Za-z_]\w{0,63}")
_CELL_MARKER = re.compile(r"#\s*%%\s+(\w+)\s*$")


def cell_at(source: str, line: int) -> str:
    """The name in the last ``# %% name`` marker at or above *line* (1-based).

    "" when there is none, or the marker holds no name.
    """
    name = ""
    for text in source.splitlines()[:line]:
        marker = text.strip()
        if marker.startswith("# %%") or marker.startswith("#%%"):
            found = _CELL_MARKER.match(marker)
            name = found.group(1) if found else ""
    return name


def _captured(step: StepRecord) -> CapturedStep:
    # A name the record refuses is left out rather than stopping the run.
    return CapturedStep(
        rows_before=step.rows_before,
        rows_after=step.rows_after,
        function_name=step.function_name
        if _FUNCTION_NAME.fullmatch(step.function_name)
        else "",
        cell=step.cell if _CELL_NAME.fullmatch(step.cell) else "",
        table=step.table,
        expands=step.expands,
        mark=step.mark,
    )


def _row_count(table: object) -> int | None:
    if not isinstance(table, Sized):
        return None
    try:
        return len(table)
    except Exception:
        return None


def _direction(results: object) -> Judgment | None:
    if not isinstance(results, Mapping):
        return None
    direction = results.get("hypothesis_direction")
    return direction if direction in get_args(Judgment) else None


def _handed_another_table(*, raw_df: object, df_clean: object) -> list[InvariantResult]:
    """A break for each table that is not the one the notebook holds by that name.

    The notebook must not hand another table to be checked in its place.
    """
    main = sys.modules.get("__main__")
    broken: list[InvariantResult] = []
    for name, handed in (("raw_df", raw_df), ("df_clean", df_clean)):
        if hasattr(main, name) and getattr(main, name) is not handed:
            broken.append(
                InvariantResult(
                    layer=InvariantLayer.C,
                    kind="close_reads_the_notebook_tables",
                    label=name,
                    outcome=InvariantOutcome.broken,
                )
            )
    return broken


def _running_cell() -> str:
    """The cell of the notebook line that is running, by the ``__main__`` frame."""
    frame = sys._getframe(1)
    while frame is not None:
        if frame.f_globals.get("__name__") == "__main__" and (
            frame.f_code.co_name == "<module>"
        ):
            source = "".join(linecache.getlines(frame.f_code.co_filename))
            return cell_at(source, frame.f_lineno)
        frame = frame.f_back  # type: ignore[assignment]
    return ""


class LineageSession:
    """Lineage tracking session. One instance per pipeline."""

    def __init__(
        self,
        name: str = "default",
        *,
        design_id: str | None = None,
    ) -> None:
        self._name = name
        self._design_id = design_id
        self._job_name = f"{name}_{uuid4().hex[:8]}"
        self._steps: list[StepRecord] = []
        self._joins: list[JoinRecord] = []

    @property
    def name(self) -> str:
        """Session name."""
        return self._name

    @property
    def design_id(self) -> str | None:
        """Associated AnalysisDesign ID."""
        return self._design_id

    @property
    def job_name(self) -> str:
        """Unique job name."""
        return self._job_name

    @property
    def steps(self) -> tuple[StepRecord, ...]:
        """Read-only view of recorded steps."""
        return tuple(self._steps)

    @property
    def joins(self) -> tuple[JoinRecord, ...]:
        """Read-only view of the joins made through ``merge``."""
        return tuple(self._joins)

    def merge(
        self,
        left: pd.DataFrame,
        right: pd.DataFrame,
        *,
        on: str | list[str],
        expect: JoinExpect,
        how: Literal["inner", "left", "right", "outer"] = "inner",
    ) -> pd.DataFrame:
        """Join like ``DataFrame.merge`` and count what the join did.

        It passes no ``validate=``, so a join that breaks *expect* does not stop
        the notebook: the command compares the counts with *expect* afterwards.
        """
        if expect not in EXPECTS:
            raise ValueError(f"expect: '{expect}' is not one of {EXPECTS}")
        keys = [on] if isinstance(on, str) else list(on)
        merged = left.merge(right, on=on, how=how)
        self._joins.append(
            JoinRecord(
                expect=expect,
                rows_left=len(left),
                rows_after=len(merged),
                duplicated_left_keys=int(
                    left.duplicated(subset=keys, keep=False).sum()
                ),
                duplicated_right_keys=int(
                    right.duplicated(subset=keys, keep=False).sum()
                ),
            )
        )
        return merged

    def close(self, *, raw_df: object, df_clean: object, results: object) -> RunCapture:
        """Hand the command the steps, the joins and the layer C results.

        The tables are the notebook's own; the keys and columns to check come
        from the design the command declared, never from an argument.
        """
        # pandas is not there when the command imports this module.
        from insight_blueprint.lineage.declared import evaluate_declared

        raw_rows = _row_count(raw_df)
        declared = evaluate_declared(
            channel.declared_scope(),
            df_clean=df_clean,
            raw_rows=raw_rows,
            steps=self._steps,
            results=results,
        )
        declared.extend(_handed_another_table(raw_df=raw_df, df_clean=df_clean))
        capture = RunCapture(
            steps=[_captured(step) for step in self._steps],
            joins=list(self._joins),
            declared=declared,
            raw_rows=raw_rows,
            clean_rows=_row_count(df_clean),
            hypothesis_direction=_direction(results),
        )
        channel.hand_over(capture)
        return capture

    def record(self, record: StepRecord) -> None:
        """Record a transformation step."""
        self._steps.append(record)

    def mark(self, name: str) -> None:
        """Name the last recorded step, so the command can find it."""
        if name not in STEP_MARKS:
            raise ValueError(f"mark: '{name}' is not in STEP_MARKS")
        if not self._steps:
            raise ValueError("mark: no step has been recorded yet")
        self._steps[-1] = replace(self._steps[-1], mark=name)

    def next_step_number(self) -> int:
        """Return the next step number."""
        return len(self._steps) + 1


def tracked_pipe(
    fn: Callable[[pd.DataFrame], pd.DataFrame],
    *,
    reason: str,
    session: LineageSession,
    table: str = "",
    expands: bool = False,
) -> Callable[[pd.DataFrame], pd.DataFrame]:
    """Wrap a pipe function and record row count changes.

    *table* names the table the step works on ("" is the main one); *expands*
    says the step may add rows.
    """
    if table and not LABEL_PATTERN.fullmatch(table):
        raise ValueError("table: a name of 1 to 64 characters, no spaces")

    def wrapper(df: pd.DataFrame) -> pd.DataFrame:
        rows_before = len(df)
        result = fn(df)
        rows_after = len(result)

        record = StepRecord(
            step_number=session.next_step_number(),
            reason=reason,
            rows_before=rows_before,
            rows_after=rows_after,
            rows_delta=rows_after - rows_before,
            timestamp=datetime.now(UTC),
            function_name=getattr(fn, "__name__", "<lambda>"),
            cell=_running_cell(),
            table=table,
            expands=expands,
        )
        session.record(record)
        return result

    return wrapper
