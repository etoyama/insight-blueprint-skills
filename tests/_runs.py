"""A record of the runs as ``design_io run`` leaves it, written for a test (ADR-0100).

``design_io run`` runs the notebook in a subprocess; a test that only reads the
record writes it here, for the files of a design as they are on file.
"""

from __future__ import annotations

from pathlib import Path

from insight_blueprint.models.check import design_digest, file_digest
from insight_blueprint.models.run import RunLog
from skills._shared import design_io, design_run
from skills._shared._atomic import atomic_write_yaml

# The notebook ``ran`` writes for a design that has none.
NOTEBOOK = "# a notebook of a test\n"


def record_run(insight: Path, design_id: str, **fields: object) -> None:
    """Add a run of the files of *design_id* as they are now to its record of runs.

    A verdict that is not on file is named null, as a run that wrote none.
    *fields* override those of the run (``closed``, ``results``, ``base_run``...).
    """
    notebooks = insight / "notebooks"
    verdict = notebooks / f"{design_id}_verdict.json"
    log = design_run.load_runs(design_id, insight)
    runs = [] if log is None else [r.model_dump(mode="json") for r in log.runs]
    runs.append(
        {
            "number": len(runs) + 1,
            "notebook_digest": file_digest(
                (notebooks / f"{design_id}.py").read_bytes()
            ),
            "verdict_digest": file_digest(verdict.read_bytes())
            if verdict.exists()
            else None,
            "design_digest": design_digest(design_io.load_design(design_id, insight)),
            "closed": True,
        }
        | fields
    )
    record = RunLog.model_validate({"design_id": design_id, "runs": runs})
    atomic_write_yaml(
        design_run.record_path(design_id, insight), record.model_dump(mode="json")
    )


def ran(insight: Path, design_ids: list[str], **fields: object) -> None:
    """Record a run of each design of *design_ids*, writing a notebook where none is.

    The run broke nothing unless *fields* say otherwise.
    """
    notebooks = insight / "notebooks"
    notebooks.mkdir(parents=True, exist_ok=True)
    for design_id in design_ids:
        notebook = notebooks / f"{design_id}.py"
        if not notebook.exists():
            notebook.write_text(NOTEBOOK, encoding="utf-8")
        record_run(insight, design_id, **fields)
