"""The scan of a run for what must not leave the machine (Epic 41).

Story 41.8 fills ``scan_run``. It imports neither ``design_run`` nor
``design_io``: the command calls it, so the dependency runs one way.
"""

from __future__ import annotations

from collections.abc import Mapping

from insight_blueprint.models.run import RunCapture, ScanCount


def scan_run(
    verdict: Mapping[str, object] | None,
    notebook: str,
    capture: RunCapture | None,
) -> list[ScanCount]:
    """The counts of what the run holds of each ``ScanKind``, without the values."""
    return []
