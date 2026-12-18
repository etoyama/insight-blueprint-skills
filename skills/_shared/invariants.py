"""The invariants a run is checked against (Epic 41).

``evaluate`` asks each layer in turn; a layer is one function of its own, so a
Story adds its layer without touching another's. Layer A reads the verdict
(here), the code part of layer B reads the notebook (``invariants_code``), the
part of layer B that reads the steps and joins the closing call hands over, and
layer E, which computes the value of a primary metric again from its material.

No invariant uses an LLM or opens a data source: the same verdict, notebook and
capture give the same results every time (US-1 AC 3). A result is named by the
kind of invariant and labelled by a name of the design only: a name the verdict
holds came from the data of the analyst (US-1 AC 5).

It imports neither ``design_run`` nor ``design_io``: the command calls it, so
the dependency runs one way.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterator, Mapping
from enum import StrEnum
from functools import partial
from itertools import groupby, pairwise
from typing import Literal, cast

from insight_blueprint.models.design import AnalysisDesign, Metric, MetricTier
from insight_blueprint.models.material import (
    Aggregation,
    MetricMaterial,
    denominator_of,
    figures_of,
    recomputed,
    single_denominator,
)
from insight_blueprint.models.run import (
    InvariantLayer,
    InvariantResult,
    Judgment,
    RunCapture,
    safe_label,
    steps_from_raw_to_clean,
)
from skills._shared import invariants_code
from skills._shared.invariant_counts import Observed, counted
from skills._shared.notebook_files import (
    Number,
    finite_number,
    judgment_word,
    verdict_metrics,
    whole_count,
)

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
        *step_results(capture),
        *material_results(design, verdict, capture),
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
    judgment = judgment_word(entry.get("judgment"))
    if value is None or None in lines or judgment is None:
        return None
    low, high = sorted(line for line in lines if line is not None)
    # On a line or beyond it, the comparison tells which way it falls.
    return {"misjudged": int(low < value < high and judgment != "inconclusive")}


def _direction(entry: Entry, direction: Judgment | None) -> Observed | None:
    # The verdict holds no hypothesis_direction: the closing call hands it over.
    judgment = judgment_word(entry.get("judgment"))
    if direction is None or judgment is None:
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


# --- layer B: the steps and joins the closing call hands over -------------------

StepCheck = Callable[[RunCapture], Observed | None]


def _step_chain(capture: RunCapture) -> Observed | None:
    raw, clean = capture.raw_rows, capture.clean_rows
    if raw is None or clean is None:
        return None
    # The main table runs from raw_df to df_clean. A step after df_clean may
    # start a subset of it anew, and one that made raw_df is no step on it, so
    # the chain is the one layer C counts the dropped rows on.
    main = steps_from_raw_to_clean(capture.steps, raw)
    # Each step starts at the rows the one before it ended at; df_clean ends
    # at the rows the last one ended at.
    ends = [raw, *(step.rows_after for step in main)]
    starts = [*(step.rows_before for step in main), clean]
    gaps = sum(end != start for end, start in zip(ends, starts, strict=True))
    others = sorted((s for s in capture.steps if s.table), key=lambda s: s.table)
    chained = len(main)
    for _, steps in groupby(others, key=lambda s: s.table):
        table = list(steps)
        chained += len(table)
        gaps += sum(a.rows_after != b.rows_before for a, b in pairwise(table))
    return {"steps": chained, "gaps": gaps}


def _rows_grow_when_declared(capture: RunCapture) -> Observed:
    grown = [s for s in capture.steps if s.rows_after > s.rows_before]
    return {"grown": len(grown), "undeclared": sum(not s.expands for s in grown)}


# The sides whose keys a join of each expectation forbids to repeat.
_UNIQUE_SIDES = {
    "1:1": ("duplicated_left_keys", "duplicated_right_keys"),
    "m:1": ("duplicated_right_keys",),
    "m:m": (),
}


def _join_expectation(capture: RunCapture) -> Observed:
    missed = sum(
        any(getattr(join, side) for side in _UNIQUE_SIDES[join.expect])
        for join in capture.joins
    )
    return {"joins": len(capture.joins), "unexpected_duplicates": missed}


_STEP_CHECKS: tuple[tuple[str, tuple[str, ...], StepCheck], ...] = (
    ("step_chain", ("gaps",), _step_chain),
    ("rows_grow_when_declared", ("undeclared",), _rows_grow_when_declared),
    ("join_expectation", ("unexpected_duplicates",), _join_expectation),
)


def step_results(capture: RunCapture | None) -> list[InvariantResult]:
    """Layer B from the records: not_checkable for a run with no closing call."""
    return [
        counted(
            InvariantLayer.B,
            kind,
            None if capture is None else check(capture),
            breaking,
        )
        for kind, breaking, check in _STEP_CHECKS
    ]


# --- layer E: the value computed again from its material -----------------------


_FIGURES = ("numerator", "denominator", "total", "count")


def _material(row: Entry) -> MetricMaterial | None:
    """The material *row* writes, read as the contract types it; None if it is none.

    The verdict keeps a number as the text written, so each is read as JSON
    first: ``12.0`` is no count here, as it is none in the notebook.
    """
    raw = row.get("material")
    if not isinstance(raw, Mapping):
        return None
    try:
        plain = {
            k: json.loads(v) if isinstance(v, Number) else v for k, v in raw.items()
        }
        material = MetricMaterial.model_validate(plain)
        # A count a float cannot hold cannot be compared with a value.
        figures = [getattr(material, name) for name in _FIGURES]
        if not all(math.isfinite(float(f)) for f in figures if f is not None):
            return None
    # More digits than int() reads, a count beyond a float, or no material
    # (a ValidationError is a ValueError).
    except (ValueError, OverflowError):
        return None
    return material


def _agree(stated: float | None, computed: float | None) -> bool:
    """Whether two figures are one, up to the rounding of a float sum.

    A count, computed as a whole number, must be equal. No value is one only
    with no value: a share of nothing states none.
    """
    if stated is None or computed is None:
        return stated is None and computed is None
    if isinstance(computed, int):
        return stated == computed
    return math.isclose(stated, computed, rel_tol=1e-9, abs_tol=1e-12)


def _groups(entry: Entry) -> list[Entry]:
    """The rows of the groups of *entry*, without the metric itself."""
    return [row for row in _all_rows(entry) if row is not entry]


def _measured_per_group(entry: Entry) -> bool:
    """Whether *entry* is a metric measured per group, in the contract's shape.

    The contract gives such a metric `groups` and no `value`: its `material`
    holds the figures the groups add up to, and no value to compute again.
    """
    return "value" not in entry and bool(_groups(entry))


def _material_value(entry: Entry, metric: Metric) -> Observed | None:
    try:
        designed: Aggregation | None = Aggregation(metric.aggregation)
    except ValueError:  # free text: the material's own kind is computed
        designed = None
    rows = [row for row in _all_rows(entry) if "material" in row]
    if not rows:
        return None
    whole_has_no_value = _measured_per_group(entry)
    unreadable = mismatched = differs = unchecked = 0
    for row in rows:
        material = _material(row)
        if material is None:
            unreadable += 1
            continue
        unchecked += designed is None
        differs += designed is not None and designed is not material.aggregation
        # The whole of a metric measured per group has no value to compute again,
        # but its material is still read and its kind still compared.
        if not (row is entry and whole_has_no_value):
            mismatched += not _agree(
                finite_number(row.get("value")), recomputed(material)
            )
    return {
        "materials": len(rows),
        "unreadable": unreadable,
        "mismatched": mismatched,
        "aggregation_differs": differs,
        "aggregation_unchecked": unchecked,
    }


def _groups_add_up(entry: Entry) -> Observed | None:
    # Groups split the whole when each holds a material of the whole's kind;
    # the contract asks groups that overlap to write none (notebook-contract).
    groups = _groups(entry)
    whole = _material(entry)
    parts = [_material(group) for group in groups]
    if not groups or whole is None:
        return None
    if any(part is None or part.aggregation is not whole.aggregation for part in parts):
        return None
    off = sum(
        not _agree(sum(getattr(part, name) for part in parts), getattr(whole, name))
        for name in figures_of(whole.aggregation)
    )
    sizes = [whole_count(row.get("sample_size")) for row in (entry, *groups)]
    counts = [size for size in sizes if size is not None]
    if len(counts) == len(sizes):  # every row writes how many rows it has
        off += sum(counts[1:]) != counts[0]
    return {"groups": len(groups), "sums_off": off}


def _denominator_rows(
    entry: Entry, capture: RunCapture | None, shared: float | None
) -> Observed | None:
    # *shared* is the denominator every metric of the verdict names, read as
    # layer C reads it: metrics of two denominators have no one step to match.
    marked = [s for s in capture.steps if s.mark == "denominator"] if capture else []
    material = _material(entry)
    if not marked or material is None or denominator_of(material) is None:
        return None
    if shared is None:
        return None
    rows = marked[-1].rows_after
    return {
        "rows_after": rows,
        "count": shared,
        "denominator_off": int(not _agree(shared, rows)),
    }


def _material_checks(
    metric: Metric, capture: RunCapture | None, shared: float | None
) -> tuple[tuple[str, tuple[str, ...], Check], ...]:
    return (
        (
            "material_value",
            ("unreadable", "mismatched", "aggregation_differs"),
            partial(_material_value, metric=metric),
        ),
        ("groups_add_up", ("sums_off",), _groups_add_up),
        (
            "denominator_rows",
            ("denominator_off",),
            partial(_denominator_rows, capture=capture, shared=shared),
        ),
    )


def material_results(
    design: AnalysisDesign,
    verdict: Mapping[str, object] | None,
    capture: RunCapture | None,
) -> list[InvariantResult]:
    """Layer E: three results per primary metric of the design, in its order.

    A metric with no material is not_checkable (US-5 AC 1). The label is the
    target of the design, never a name of a group the verdict holds.
    """
    written = dict(verdict_metrics(dict(verdict))) if verdict is not None else {}
    shared = single_denominator(_material(entry) for entry in written.values())
    results: list[InvariantResult] = []
    for metric in design.metrics:
        if metric.tier is not MetricTier.primary:
            continue
        entry = written.get(metric.target)
        checks = _material_checks(metric, capture, shared)
        results += [
            counted(
                InvariantLayer.E,
                kind,
                None if entry is None else check(entry),
                breaking,
                label=safe_label(metric.target),
            )
            for kind, breaking, check in checks
        ]
    return results


# --- layer D: the same input run again ------------------------------------------


class AgainKind(StrEnum):
    """The kinds of layer D; the check picks its sentence by them (FLOW-0027)."""

    # What a run again found: held or broken.
    same_verdict_again = "same_verdict_again"
    # A run of a design that reads local sources only, not run again yet: the
    # first step of the check runs it again.
    not_run_again_yet = "not_run_again_yet"
    # A run of a design that reads another source: never run again.
    source_not_local = "source_not_local"


def _count_moved(
    before: Mapping[str, object], after: Mapping[str, object]
) -> tuple[int, int]:
    """The metrics, and the other keys of the verdict, whose value is not the same."""
    metrics = (before.get("metrics"), after.get("metrics"))
    whole = [
        key
        for key in before.keys() | after.keys()
        if key != "metrics" and before.get(key) != after.get(key)
    ]
    if not all(isinstance(m, dict) for m in metrics):
        return int(metrics[0] != metrics[1]), len(whole)
    first, second = cast(tuple[dict, dict], metrics)
    return (
        sum(first.get(n) != second.get(n) for n in first.keys() | second.keys()),
        len(whole),
    )


def again_result(
    before: Mapping[str, object], after: Mapping[str, object] | None
) -> InvariantResult:
    """Layer D: whether the run again wrote the verdict the run before it wrote.

    Both are what ``notebook_files.parse_verdict`` returns, so a number is
    compared as the text the notebook wrote and the order of keys is no
    difference. *after* is None when the run again wrote no verdict that
    parses: the same input did not give the same verdict, so it breaks.
    """
    metrics, parts = (0, 0) if after is None else _count_moved(before, after)
    observed = {
        "metrics_moved": metrics,
        "parts_moved": parts,
        "verdict_unread": int(after is None),
    }
    return counted(
        InvariantLayer.D, AgainKind.same_verdict_again.value, observed, tuple(observed)
    )


def not_run_again(
    kind: Literal[AgainKind.not_run_again_yet, AgainKind.source_not_local],
) -> InvariantResult:
    """Layer D of a run that was not run again: not yet, or never for a source not local."""
    return counted(InvariantLayer.D, kind.value, None, ())
