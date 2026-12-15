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

from collections.abc import Callable, Iterator, Mapping
from functools import partial

from insight_blueprint.models.design import AnalysisDesign, MetricTier
from insight_blueprint.models.run import (
    InvariantLayer,
    InvariantResult,
    Judgment,
    RunCapture,
    safe_label,
)
from skills._shared import invariants_code
from skills._shared.invariant_counts import Observed, counted
from skills._shared.notebook_files import (
    Number,
    finite_number,
    verdict_metrics,
    whole_count,
)
from skills._shared.verdict_table import MetricJudgment

_JUDGMENTS = frozenset(word.value for word in MetricJudgment)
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
    return float(value) if isinstance(value, Number) else None


def _all_rows(entry: Entry) -> Iterator[Entry]:
    """The metric itself and each of its groups."""
    yield entry
    groups = entry.get("groups")
    if isinstance(groups, list):
        yield from (row for row in groups if isinstance(row, Mapping))


def _rows(entry: Entry) -> Iterator[Entry]:
    """The metric and each group that has rows: the mean of no rows is NaN."""
    return (row for row in _all_rows(entry) if whole_count(row.get("sample_size")) != 0)


def _interval(row: Entry) -> Entry | None:
    """The interval of *row* when it is whole; a partial one is none (contract)."""
    interval = row.get("interval")
    if not isinstance(interval, Mapping):
        return None
    if not all(key in interval for key in ("kind", "level", "lower", "upper")):
        return None
    return interval


# --- the invariants of layer A -------------------------------------------------
# Each reads one metric of the verdict into counts; None when the metric writes
# nothing the invariant reads.

Check = Callable[[Entry], Observed | None]


def _finite_values(entry: Entry) -> Observed | None:
    written = [row[key] for row in _rows(entry) for key in _FINITE_KEYS if key in row]
    written += [
        interval[end]
        for row in _rows(entry)
        if (interval := _interval(row)) is not None
        for end in ("lower", "upper")
    ]
    if not written:
        return None
    non_finite = sum(finite_number(value) is None for value in written)
    return {"numbers": len(written), "non_finite": non_finite}


def _interval_bounds(entry: Entry) -> Observed | None:
    intervals = [(row, i) for row in _rows(entry) if (i := _interval(row)) is not None]
    if not intervals:
        return None
    reversed_ = level_out = value_outside = 0
    for row, interval in intervals:
        level = _number(interval["level"])
        level_out += level is None or not 0 < level < 1
        lower, upper = (
            finite_number(interval["lower"]),
            finite_number(interval["upper"]),
        )
        if lower is None or upper is None:
            continue  # finite_values counts an end that is not a number
        reversed_ += lower > upper
        value = finite_number(row.get("value"))
        value_outside += (
            interval["kind"] in _HOLDS_ITS_VALUE
            and value is not None
            and not lower <= value <= upper
        )
    return {
        "intervals": len(intervals),
        "reversed": reversed_,
        "level_out_of_range": level_out,
        "value_outside": value_outside,
    }


def _p_value_range(entry: Entry) -> Observed | None:
    written = [_number(row["p_value"]) for row in _rows(entry) if "p_value" in row]
    if not written:
        return None
    out = sum(not (p is not None and 0 <= p <= 1) for p in written)
    return {"p_values": len(written), "p_out_of_range": out}


def _judgment_between_lines(entry: Entry) -> Observed | None:
    value = finite_number(entry.get("value"))
    lines = [finite_number(entry.get(key)) for key in ("support_line", "reject_line")]
    judgment = entry.get("judgment")
    if value is None or None in lines or judgment not in _JUDGMENTS:
        return None
    low, high = sorted(line for line in lines if line is not None)
    # On a line or beyond it, the comparison tells which way it falls.
    return {"misjudged": int(low < value < high and judgment != "inconclusive")}


def _direction(entry: Entry, direction: Judgment | None) -> Observed | None:
    # The verdict holds no hypothesis_direction: the closing call hands it over.
    judgment = entry.get("judgment")
    if direction is None or judgment not in _JUDGMENTS:
        return None
    return {"misjudged": int(direction != judgment)}


def _sample_size_integer(entry: Entry) -> Observed | None:
    # A group of no rows still writes how many it has.
    written = [row["sample_size"] for row in _all_rows(entry) if "sample_size" in row]
    if not written:
        return None
    not_count = sum(whole_count(size) is None for size in written)
    return {"sample_sizes": len(written), "not_count": not_count}


# Each invariant: its kind, the count that breaks it, and its check.
_EVERY_METRIC: tuple[tuple[str, tuple[str, ...], Check], ...] = (
    ("finite_values", ("non_finite",), _finite_values),
    (
        "interval_bounds",
        ("reversed", "level_out_of_range", "value_outside"),
        _interval_bounds,
    ),
    ("p_value_range", ("p_out_of_range",), _p_value_range),
)


def _primary_metric(
    direction: Judgment | None,
) -> tuple[tuple[str, tuple[str, ...], Check], ...]:
    return (
        ("judgment_between_lines", ("misjudged",), _judgment_between_lines),
        (
            "hypothesis_direction",
            ("misjudged",),
            partial(_direction, direction=direction),
        ),
        ("sample_size_integer", ("not_count",), _sample_size_integer),
    )


def verdict_results(
    design: AnalysisDesign,
    verdict: Mapping[str, object] | None,
    capture: RunCapture | None,
) -> list[InvariantResult]:
    """Layer A: one result per invariant and metric of the design, in its order.

    The rows are the same with or without a verdict, so a run without one says
    not_checkable where a run with one says held or broken. A metric the
    verdict does not name is not_checkable: ``design_io check`` reports it. A
    name the verdict holds is never a label: it may come from the data.
    """
    written = dict(verdict_metrics(dict(verdict))) if verdict is not None else {}
    primary = _primary_metric(capture.hypothesis_direction if capture else None)
    results: list[InvariantResult] = []
    for metric in design.metrics:
        entry = written.get(metric.target)
        checks = _EVERY_METRIC + (primary if metric.tier is MetricTier.primary else ())
        results += [
            counted(
                InvariantLayer.A,
                kind,
                None if entry is None else check(entry),
                breaking,
                label=safe_label(metric.target),
            )
            for kind, breaking, check in checks
        ]
    return results
