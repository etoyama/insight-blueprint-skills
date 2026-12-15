"""The check of a design the integration tests record after a run."""

from __future__ import annotations

from pathlib import Path

from insight_blueprint.models.check import CheckSubject
from skills._shared import design_check

# The subjects a check agent reads; the command writes the invariants itself.
READ = (
    "population",
    "grain",
    "denominator",
    "extraction",
    "compared_against",
    "criterion",
)


def invariants_of_the_check(base: Path, design_id: str) -> design_check.CheckItem:
    """Record a check that agrees on all a check agent reads; its item of the invariants."""
    reading = design_check.check_reading(design_id, base)
    payload = {
        "checked_by": "check_agent",
        "verdict_digest": reading.verdict_digest,
        "design_digest": reading.design_digest,
        "notebook_digest": reading.notebook_digest,
        "items": [{"subject": s, "result": "agrees"} for s in READ],
    }
    check = design_check.record_check(design_id, payload, base).check
    assert check is not None
    [item] = [i for i in check.items if i.subject is CheckSubject.invariants]
    return item
