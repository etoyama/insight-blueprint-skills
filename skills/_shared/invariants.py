"""The invariants a run is checked against (Epic 41).

Stories 41.4 and 41.5 fill ``evaluate``. It imports neither ``design_run`` nor
``design_io``: the command calls it, so the dependency runs one way.
"""

from __future__ import annotations

from collections.abc import Mapping

from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.run import InvariantResult, RunCapture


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
    return []
