"""How a count of what an invariant read becomes its result (Epic 41).

Every layer the command evaluates reads its input into counts and leaves the
outcome to ``counted``. None stands for input that is not there to read (no
verdict, no p-value written, code that does not parse); counts that are all 0
stand for input read and found clean, so a notebook with no merge holds.
"""

from __future__ import annotations

from insight_blueprint.models.run import (
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
)

# A count, or a figure of the material a count is compared with (layer E).
Observed = dict[str, int | float]


def counted(
    layer: InvariantLayer,
    kind: str,
    observed: Observed | None,
    breaking: tuple[str, ...],
    label: str = "",
) -> InvariantResult:
    """The result of *kind*: broken when a count named in *breaking* is not 0."""
    if observed is None:
        outcome = InvariantOutcome.not_checkable
    elif any(observed[name] for name in breaking):
        outcome = InvariantOutcome.broken
    else:
        outcome = InvariantOutcome.held
    return InvariantResult(
        layer=layer, kind=kind, label=label, outcome=outcome, observed=observed or {}
    )
