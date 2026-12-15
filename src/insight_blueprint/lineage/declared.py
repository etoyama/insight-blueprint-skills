"""Layer C: the invariants a design declares, on the tables the notebook holds.

Evaluated in the notebook process by ``LineageSession.close`` (Epic 41,
ADR-0100): no LLM, no read of a data source, and no exception that stops the
run. Every result holds names and counts, never a value of a row.

A declared invariant that cannot be checked (its column is gone, the table is
not a frame, the check raised) is ``broken``, not ``not_checkable``: a break
must not vanish when the notebook renames a column. A kind the design did not
declare is ``not_checkable``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date
from decimal import Decimal
from fractions import Fraction
from functools import partial

import pandas as pd
from pydantic import ValidationError

from insight_blueprint.models.design import DataScope, ExpectedCount
from insight_blueprint.models.material import Aggregation, MetricMaterial
from insight_blueprint.models.run import (
    DECLARED_KINDS,
    CapturedStep,
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    safe_label,
)

_Observed = dict[str, int | float]
# What a check says: whether it held, and the counts it saw.
_Check = Callable[[], tuple[bool, _Observed]]

# The cells of the contract that run after df_clean is made. A step of any
# other cell counts as a step that made df_clean, so a notebook cannot drop
# rows unseen by naming a cell of its own.
_CELLS_AFTER_CLEAN = frozenset({"analysis", "viz", "verdict", "lineage"})
# The cells that run until raw_df is made.
_CELLS_UNTIL_RAW = frozenset({"imports", "data_load"})
# The contract names of the two tables the closing call takes.
_TABLE_NAMES = ("raw_df", "df_clean")


def evaluate_declared(
    scope: DataScope | None,
    *,
    df_clean: object,
    raw_rows: int | None,
    steps: Sequence[CapturedStep],
    results: object,
) -> list[InvariantResult]:
    """One or more results for every kind of ``DECLARED_KINDS``, in that order.

    *steps* are the steps as the record holds them, so what is counted here is
    what a reader of the record sees.
    """
    out: list[InvariantResult] = []
    for kind, keys in DECLARED_KINDS.items():
        checks_of = _CHECKS[kind]  # a kind with no check of its own is a bug
        if scope is None or all(getattr(scope, key) is None for key in keys):
            out.append(_result(kind, "", InvariantOutcome.not_checkable, {}))
            continue
        checks = checks_of(scope, df_clean, raw_rows, steps, results)
        out.extend(_run(kind, label, check) for label, check in checks)
    return out


def handed_another_table(
    main: object, *, raw_df: object, df_clean: object
) -> list[InvariantResult]:
    """A break for each table that is not the one *main* holds by that name.

    *main* is the module the notebook runs as. The notebook must not hand
    another table to be checked in the place of its own.
    """
    handed = dict(zip(_TABLE_NAMES, (raw_df, df_clean), strict=True))
    return [
        _result("close_reads_the_notebook_tables", name, InvariantOutcome.broken, {})
        for name, table in handed.items()
        if hasattr(main, name) and getattr(main, name) is not table
    ]


def _result(
    kind: str, label: str, outcome: InvariantOutcome, observed: _Observed
) -> InvariantResult:
    return InvariantResult(
        layer=InvariantLayer.C,
        kind=kind,
        label=safe_label(label),
        outcome=outcome,
        observed=observed,
    )


def _run(kind: str, label: str, check: _Check) -> InvariantResult:
    # One place turns a failing check into a break, so no check can stop the run.
    try:
        held, observed = check()
    except Exception:
        return _result(kind, label, InvariantOutcome.broken, {})
    outcome = InvariantOutcome.held if held else InvariantOutcome.broken
    return _result(kind, label, outcome, observed)


_Checks = list[tuple[str, _Check]]


def _grain_unique_checks(scope: DataScope, df: object, *_: object) -> _Checks:
    return [("", partial(_grain_unique, df, scope.grain_keys or []))]


def _grain_no_missing_checks(scope: DataScope, df: object, *_: object) -> _Checks:
    return [
        (key, partial(_grain_no_missing, df, key)) for key in scope.grain_keys or []
    ]


def _period_within_checks(scope: DataScope, df: object, *_: object) -> _Checks:
    # A design that bounds a period names its column (DataScope checks it).
    column = scope.period_column or ""
    check = partial(_period_within, df, column, scope.period_start, scope.period_end)
    return [(column, check)]


def _value_range_checks(scope: DataScope, df: object, *_: object) -> _Checks:
    return [
        (column, partial(_value_range, df, column, bounds.min, bounds.max))
        for column, bounds in (scope.ranges or {}).items()
    ]


def _dropped_share_checks(
    scope: DataScope,
    _df: object,
    raw_rows: int | None,
    steps: Sequence[CapturedStep],
    *_: object,
) -> _Checks:
    return [("", partial(_dropped_share, raw_rows, steps, scope.max_dropped_share))]


def _denominator_count_checks(
    scope: DataScope,
    _df: object,
    _raw_rows: int | None,
    steps: Sequence[CapturedStep],
    results: object,
) -> _Checks:
    return [("", partial(_denominator_count, steps, results, scope.denominator_count))]


# The checks of each kind of DECLARED_KINDS, asked only when one of its keys
# is declared.
_CHECKS: dict[str, Callable[..., _Checks]] = {
    "grain_unique": _grain_unique_checks,
    "grain_no_missing": _grain_no_missing_checks,
    "period_within": _period_within_checks,
    "value_range": _value_range_checks,
    "dropped_share": _dropped_share_checks,
    "denominator_count": _denominator_count_checks,
}


def _frame(df: object) -> pd.DataFrame:
    if not isinstance(df, pd.DataFrame):
        raise TypeError("the table is not a DataFrame")
    return df


def _column(df: object, name: str) -> pd.Series:
    column = _frame(df)[name]
    if not isinstance(column, pd.Series):  # a repeated column name gives a frame
        raise TypeError("the name does not pick one column")
    return column


def _grain_unique(df: object, keys: list[str]) -> tuple[bool, _Observed]:
    frame = _frame(df)
    for key in keys:
        _column(frame, key)  # each key picks one column, as in the other checks
    duplicated = int(frame.duplicated(subset=keys, keep=False).sum())
    return duplicated == 0, {"rows": len(frame), "duplicated": duplicated}


def _grain_no_missing(df: object, key: str) -> tuple[bool, _Observed]:
    column = _column(df, key)
    missing = int(column.isna().sum())
    return missing == 0, {"rows": len(column), "missing": missing}


# An ISO 8601 moment and the offset that ends it (a date alone has none).
_MOMENT_WITH_OFFSET = (
    r"^(.*[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)\s*(?:Z|[+-]\d{2}(?::?\d{2})?)$"
)


def _period_within(
    df: object, name: str, start: date | None, end: date | None
) -> tuple[bool, _Observed]:
    column = _column(df, name)
    if pd.api.types.is_datetime64_any_dtype(column):
        parsed = column
    else:
        # ISO 8601 only: an inferred format would be fixed by the first value
        # and would guess the order of day and month. The offset is cut first,
        # so each value is read by its own wall clock (a zone with summer time
        # writes two offsets in one column, which pandas refuses to parse).
        text = column.astype("string").str.replace(
            _MOMENT_WITH_OFFSET, r"\1", regex=True
        )
        parsed = pd.to_datetime(text, errors="coerce", format="ISO8601")
    if getattr(parsed.dt, "tz", None) is not None:
        parsed = parsed.dt.tz_localize(None)  # the wall clock, not a conversion
    # A null is the grain's business (grain_no_missing), so it never breaks here.
    missing = column.isna()
    outside = parsed.isna() & ~missing  # a value that does not parse
    if start is not None:
        outside = outside | (parsed < pd.Timestamp(start))
    if end is not None:
        outside = outside | (parsed >= pd.Timestamp(end) + pd.Timedelta(days=1))
    out_of_range = int(outside.fillna(False).astype(bool).sum())
    return out_of_range == 0, {
        "rows": len(column),
        "out_of_range": out_of_range,
        "missing": int(missing.sum()),
    }


def _value_range(
    df: object, name: str, low: float | None, high: float | None
) -> tuple[bool, _Observed]:
    column = _column(df, name)
    values = (
        column
        if pd.api.types.is_numeric_dtype(column)
        else pd.to_numeric(column, errors="coerce")
    )
    missing = column.isna()
    outside = values.isna() & ~missing  # a value that does not convert
    if low is not None:
        outside = outside | (values < low)
    if high is not None:
        outside = outside | (values > high)
    out_of_range = int(outside.fillna(False).astype(bool).sum())
    return out_of_range == 0, {
        "rows": len(column),
        "out_of_range": out_of_range,
        "missing": int(missing.sum()),
    }


def _dropped_share(
    raw_rows: int | None, steps: Sequence[CapturedStep], limit: float | None
) -> tuple[bool, _Observed]:
    if raw_rows is None or limit is None:
        raise ValueError("the rows of the raw table are not known")
    dropped = sum(
        max(0, step.rows_before - step.rows_after)
        for step in _steps_from_raw_to_clean(steps, raw_rows)
    )
    # Exact, so that a share equal to the limit holds.
    share = Fraction(dropped, raw_rows) if raw_rows else Fraction(0)
    held = share <= Fraction(Decimal(str(limit)))
    return held, {"rows_before": raw_rows, "dropped": dropped, "share": float(share)}


def _steps_from_raw_to_clean(
    steps: Sequence[CapturedStep], raw_rows: int
) -> list[CapturedStep]:
    """The steps of the main table that ran on raw_df and made df_clean.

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


def _denominator_count(
    steps: Sequence[CapturedStep], results: object, expected: ExpectedCount | None
) -> tuple[bool, _Observed]:
    count = _counted_denominator(steps, results)
    if count is None or expected is None:
        raise ValueError("no marked step and no single denominator in the metrics")
    # Decimal, so that a float product does not move the edge.
    slack = Decimal(str(expected.tolerance))
    lower = Decimal(expected.expected) * (1 - slack)
    upper = Decimal(expected.expected) * (1 + slack)
    return lower <= Decimal(str(count)) <= upper, {"count": count}


def _counted_denominator(
    steps: Sequence[CapturedStep], results: object
) -> int | float | None:
    marked = [step for step in steps if step.mark == "denominator"]
    if marked:
        return marked[-1].rows_after
    metrics = results.get("metrics") if isinstance(results, Mapping) else None
    if not isinstance(metrics, Mapping):
        return None
    found: set[int | float] = set()
    for entry in metrics.values():
        material = entry.get("material") if isinstance(entry, Mapping) else None
        if material is None:
            continue
        try:
            parsed = MetricMaterial.model_validate(material)
        except ValidationError:
            continue
        if parsed.aggregation is Aggregation.ratio:
            number = parsed.denominator
        elif parsed.aggregation in (Aggregation.mean, Aggregation.count):
            number = parsed.count
        else:
            number = None
        if number is not None:
            found.add(number)
    return found.pop() if len(found) == 1 else None
