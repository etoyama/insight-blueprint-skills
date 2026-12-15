"""The invariants a run is checked against (Epic 41).

``evaluate`` asks each layer in turn; a layer is one function of its own, so a
Story adds its layer without touching another's. Layer A reads the verdict
(here), the code part of layer B reads the notebook (``invariants_code``).
Story 41.5 adds layer E and the part of layer B that reads the steps.

No invariant uses an LLM or opens a data source: the same verdict, notebook and
capture give the same results every time (US-1 AC 3). A result is named by the
kind of invariant and labelled by a name of the design only: a name the verdict
holds came from the data of the analyst (US-1 AC 5).

It imports neither ``design_run`` nor ``design_io``: the command calls it, so
the dependency runs one way.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator, Mapping

from insight_blueprint.models.design import AnalysisDesign, Metric, MetricTier
from insight_blueprint.models.run import (
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
    RunCapture,
    safe_label,
)
from skills._shared import invariants_code
from skills._shared.notebook_files import Number

_JUDGMENTS = ("supported", "rejected", "inconclusive")
# The numbers of a metric or a group that are never missing (Architecture, layer A).
_FINITE_KEYS = ("value", "support_line", "reject_line", "threshold")
# An interval of these kinds always holds the value it is the interval of; an
# HDI of a skewed posterior may leave its mean out, a prediction interval is of
# another quantity.
_HOLDS_ITS_VALUE = ("confidence",)

Entry = Mapping[str, object]


def evaluate(
    design: AnalysisDesign,
    verdict: Mapping[str, object] | None,
    notebook: str,
    capture: RunCapture | None,
) -> list[InvariantResult]:
    """The results of the invariants of the design for one run.

    *verdict* is what ``notebook_files.parse_verdict`` returns; None when the
    run wrote none or wrote one that does not parse. Either way there is no
    verdict to check, which an invariant that needs one says as not_checkable.
    """
    return [
        *verdict_results(design, verdict, capture),
        *invariants_code.code_results(notebook),
    ]


# --- reading the verdict -------------------------------------------------------


def _number(value: object) -> float | None:
    """The number *value* is, NaN and infinity included; None for any other."""
    if not isinstance(value, Number):
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _finite(value: object) -> float | None:
    number = _number(value)
    return number if number is not None and math.isfinite(number) else None


def _count(value: object) -> int | None:
    """The whole number of 0 or more the notebook wrote; None for any other."""
    if not isinstance(value, Number):
        return None
    try:
        whole = int(value)
    except ValueError:
        return None
    return whole if whole >= 0 and str(whole) == value else None


def _empty_group(row: Entry) -> bool:
    # The mean of no rows is NaN: a group with no rows may miss its numbers.
    return _count(row.get("sample_size")) == 0


def _rows(entry: Entry) -> Iterator[Entry]:
    """The metric itself and each of its groups that has rows."""
    yield entry
    groups = entry.get("groups")
    if isinstance(groups, list):
        for row in groups:
            if isinstance(row, Mapping) and not _empty_group(row):
                yield row


def _interval(row: Entry) -> Entry | None:
    """The interval of *row* when it is whole; a partial one is none (contract)."""
    interval = row.get("interval")
    if not isinstance(interval, Mapping):
        return None
    if not all(key in interval for key in ("kind", "level", "lower", "upper")):
        return None
    return interval


# --- the invariants of layer A -------------------------------------------------

Observation = tuple[InvariantOutcome, dict[str, int]]
Check = Callable[[Entry, RunCapture | None], Observation]


def _outcome(checked: int, *failed: int) -> InvariantOutcome:
    if not checked:
        return InvariantOutcome.not_checkable
    return InvariantOutcome.broken if any(failed) else InvariantOutcome.held


def _finite_values(entry: Entry, capture: RunCapture | None) -> Observation:
    written = [
        row[key] for row in _rows(entry) for key in _FINITE_KEYS if key in row
    ] + [
        interval[end]
        for row in _rows(entry)
        if (interval := _interval(row)) is not None
        for end in ("lower", "upper")
    ]
    non_finite = sum(_finite(value) is None for value in written)
    return _outcome(len(written), non_finite), {
        "numbers": len(written),
        "non_finite": non_finite,
    }


def _interval_bounds(entry: Entry, capture: RunCapture | None) -> Observation:
    intervals = reversed_ = level_out = value_outside = 0
    for row in _rows(entry):
        interval = _interval(row)
        if interval is None:
            continue
        intervals += 1
        lower, upper = _finite(interval["lower"]), _finite(interval["upper"])
        level = _number(interval["level"])
        if level is None or not 0 < level < 1:
            level_out += 1
        if lower is None or upper is None:
            continue  # finite_values counts an end that is not a number
        if lower > upper:
            reversed_ += 1
        value = _finite(row.get("value"))
        if (
            interval["kind"] in _HOLDS_ITS_VALUE
            and value is not None
            and not lower <= value <= upper
        ):
            value_outside += 1
    return _outcome(intervals, reversed_, level_out, value_outside), {
        "intervals": intervals,
        "reversed": reversed_,
        "level_out_of_range": level_out,
        "value_outside": value_outside,
    }


def _p_value_range(entry: Entry, capture: RunCapture | None) -> Observation:
    written = [row["p_value"] for row in _rows(entry) if "p_value" in row]
    out = sum(not (p is not None and 0 <= p <= 1) for p in map(_number, written))
    return _outcome(len(written), out), {
        "p_values": len(written),
        "p_out_of_range": out,
    }


def _judgment_between_lines(entry: Entry, capture: RunCapture | None) -> Observation:
    value = _finite(entry.get("value"))
    lines = [_finite(entry.get(key)) for key in ("support_line", "reject_line")]
    judgment = entry.get("judgment")
    if value is None or None in lines or judgment not in _JUDGMENTS:
        return InvariantOutcome.not_checkable, {}
    low, high = sorted(line for line in lines if line is not None)
    # On a line or beyond it, the comparison tells which way it falls.
    between = low < value < high
    return _outcome(1, between and judgment != "inconclusive"), {}


def _sample_size_integer(entry: Entry, capture: RunCapture | None) -> Observation:
    written = [row["sample_size"] for row in _all_rows(entry) if "sample_size" in row]
    not_count = sum(_count(size) is None for size in written)
    return _outcome(len(written), not_count), {
        "sample_sizes": len(written),
        "not_count": not_count,
    }


def _all_rows(entry: Entry) -> Iterator[Entry]:
    """The metric and every group, an empty group included: its size is read."""
    yield entry
    groups = entry.get("groups")
    if isinstance(groups, list):
        yield from (row for row in groups if isinstance(row, Mapping))


def _direction(entry: Entry, capture: RunCapture | None) -> Observation:
    # The verdict holds no hypothesis_direction: the closing call hands it over.
    direction = capture.hypothesis_direction if capture else None
    judgment = entry.get("judgment")
    if direction is None or judgment not in _JUDGMENTS:
        return InvariantOutcome.not_checkable, {}
    return _outcome(1, direction != judgment), {}


_EVERY_METRIC: tuple[tuple[str, Check], ...] = (
    ("finite_values", _finite_values),
    ("interval_bounds", _interval_bounds),
    ("p_value_range", _p_value_range),
)
_PRIMARY_METRIC: tuple[tuple[str, Check], ...] = (
    ("judgment_between_lines", _judgment_between_lines),
    ("hypothesis_direction", _direction),
    ("sample_size_integer", _sample_size_integer),
)


def _metric_results(
    metric: Metric, entry: Entry | None, capture: RunCapture | None
) -> Iterator[InvariantResult]:
    checks = _EVERY_METRIC
    if metric.tier is MetricTier.primary:
        checks += _PRIMARY_METRIC
    label = safe_label(metric.target)
    for kind, check in checks:
        outcome, observed = (
            (InvariantOutcome.not_checkable, {})
            if entry is None
            else check(entry, capture)
        )
        yield InvariantResult(
            layer=InvariantLayer.A,
            kind=kind,
            label=label,
            outcome=outcome,
            observed=observed if outcome is not InvariantOutcome.not_checkable else {},
        )


def verdict_results(
    design: AnalysisDesign,
    verdict: Mapping[str, object] | None,
    capture: RunCapture | None,
) -> list[InvariantResult]:
    """Layer A: one result per invariant and metric of the design, in its order.

    The rows are the same with or without a verdict, so a run without one says
    not_checkable where a run with one says held or broken. A metric the
    verdict does not name is not_checkable: ``design_io check`` reports it.
    """
    metrics = verdict.get("metrics") if verdict is not None else None
    written = metrics if isinstance(metrics, Mapping) else {}
    results: list[InvariantResult] = []
    for metric in design.metrics:
        entry = written.get(metric.target)
        results += _metric_results(
            metric, entry if isinstance(entry, Mapping) else None, capture
        )
    return results
