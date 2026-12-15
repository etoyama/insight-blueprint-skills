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

import pandas as pd
from pydantic import ValidationError

from insight_blueprint.lineage.tracker import StepRecord
from insight_blueprint.models.design import DataScope
from insight_blueprint.models.material import Aggregation, MetricMaterial
from insight_blueprint.models.run import (
    DECLARED_KINDS,
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    safe_label,
)

_Observed = dict[str, int | float]
# What a check says: whether it held, and the counts it saw.
_Check = Callable[[], tuple[bool, _Observed]]


def evaluate_declared(
    scope: DataScope | None,
    *,
    df_clean: object,
    raw_rows: int | None,
    steps: Sequence[StepRecord],
    results: object,
) -> list[InvariantResult]:
    """The results of every kind of ``DECLARED_KINDS``, in that order."""
    out: list[InvariantResult] = []
    for kind in DECLARED_KINDS:
        checks = _checks(kind, scope, df_clean, raw_rows, steps, results)
        if not checks:
            out.append(_result(kind, "", InvariantOutcome.not_checkable, {}))
        else:
            out.extend(_run(kind, label, check) for label, check in checks)
    return out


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


def _checks(
    kind: str,
    scope: DataScope | None,
    df: object,
    raw_rows: int | None,
    steps: Sequence[StepRecord],
    results: object,
) -> list[tuple[str, _Check]]:
    """The checks a kind has: none when the design did not declare it."""
    if scope is None:
        return []
    if kind in ("grain_unique", "grain_no_missing"):
        keys = scope.grain_keys
        if keys is None:
            return []
        if kind == "grain_unique":
            return [("", lambda: _grain_unique(df, keys))]
        return [(key, lambda key=key: _grain_no_missing(df, key)) for key in keys]
    if kind == "period_within":
        if scope.period_column is None:
            return []
        column = scope.period_column
        start, end = scope.period_start, scope.period_end
        return [(column, lambda: _period_within(df, column, start, end))]
    if kind == "value_range":
        if scope.ranges is None:
            return []
        return [
            (column, lambda column=column, r=r: _value_range(df, column, r.min, r.max))
            for column, r in scope.ranges.items()
        ]
    if kind == "dropped_share":
        limit = scope.max_dropped_share
        if limit is None:
            return []
        return [("", lambda: _dropped_share(raw_rows, steps, limit))]
    expected = scope.denominator_count
    if expected is None:
        return []
    return [
        (
            "",
            lambda: _denominator_count(
                steps, results, expected.expected, expected.tolerance
            ),
        )
    ]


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
    duplicated = int(frame[keys].duplicated(keep=False).sum())
    return duplicated == 0, {"rows": len(frame), "duplicated": duplicated}


def _grain_no_missing(df: object, key: str) -> tuple[bool, _Observed]:
    column = _column(df, key)
    missing = int(column.isna().sum())
    return missing == 0, {"rows": len(column), "missing": missing}


def _period_within(
    df: object, name: str, start: date | None, end: date | None
) -> tuple[bool, _Observed]:
    column = _column(df, name)
    parsed = (
        column
        if pd.api.types.is_datetime64_any_dtype(column)
        # ISO 8601 only: an inferred format would be fixed by the first value
        # and would guess the order of day and month.
        else pd.to_datetime(column, errors="coerce", format="ISO8601")
    )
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
    raw_rows: int | None, steps: Sequence[StepRecord], limit: float
) -> tuple[bool, _Observed]:
    if raw_rows is None:
        raise ValueError("the rows of the raw table are not known")
    # The steps of the analysis cell come after df_clean was made.
    dropped = sum(
        max(0, step.rows_before - step.rows_after)
        for step in steps
        if step.table == "" and step.cell in ("", "data_prep")
    )
    share = dropped / raw_rows if raw_rows else 0.0
    # Exact, so that a share equal to the limit holds.
    held = (Fraction(dropped, raw_rows) if raw_rows else Fraction(0)) <= Fraction(
        Decimal(str(limit))
    )
    return held, {"rows_before": raw_rows, "dropped": dropped, "share": share}


def _denominator_count(
    steps: Sequence[StepRecord], results: object, expected: int, tolerance: float
) -> tuple[bool, _Observed]:
    count = _counted_denominator(steps, results)
    if count is None:
        raise ValueError("no marked step and no single denominator in the metrics")
    # Decimal, so that a float product does not move the edge.
    slack = Decimal(str(tolerance))
    lower = Decimal(expected) * (1 - slack)
    upper = Decimal(expected) * (1 + slack)
    return lower <= Decimal(str(count)) <= upper, {"count": count}


def _counted_denominator(
    steps: Sequence[StepRecord], results: object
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
