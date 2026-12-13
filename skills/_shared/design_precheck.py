"""The precheck of the data: what the design reads, the record, its writer (ADR-0094).

``record_probe`` reads each source the design names, through ``source_probe``,
and writes what the columns hold to ``.insight/designs/{id}_precheck.yaml``.
This module never opens a data source and never looks inside a ``connection``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ruamel.yaml import YAMLError

from insight_blueprint.models.common import now_jst
from insight_blueprint.models.precheck import DataProbe, DesignPrecheck
from insight_blueprint.validate import analysis_started, validate_schema
from skills._shared._atomic import atomic_write_yaml, write_lock
from skills._shared.config_loader import load_probe_config
from skills._shared.design_files import DEFAULT_BASE_DIR, load_design, read_yaml
from skills._shared.ids import SAFE_ID_PATTERN
from skills._shared.source_probe import probe_source


def _record_path(design_id: str, base_dir: Path) -> Path:
    return Path(base_dir) / "designs" / f"{design_id}_precheck.yaml"


def _source_ids(design_id: str, base_dir: Path) -> list[str]:
    """The sources of the design, each once; refuses a design the precheck is not for."""
    data = load_design(design_id, base_dir)
    if not data:
        raise ValueError(f"Design '{design_id}' not found")
    design = validate_schema(data)
    if analysis_started(design):
        raise ValueError(
            f"{design_id}: the analysis has started; the precheck is of the data "
            "before it"
        )
    ids = list(dict.fromkeys(design.source_ids))
    if not ids:
        raise ValueError(f"{design_id}: the design names no source_ids to probe")
    return ids


def _catalog_source(source_id: str, base_dir: Path) -> dict:
    # Read from the file, not through catalog_io: catalog_io imports design_io,
    # which imports this module.
    if not SAFE_ID_PATTERN.fullmatch(source_id):
        raise ValueError(f"Invalid source_id '{source_id}': must match [a-zA-Z0-9_-]+")
    try:
        source = read_yaml(Path(base_dir) / "catalog" / "sources" / f"{source_id}.yaml")
    # The text of the error may quote the file, and the file holds the connection.
    except (ValueError, YAMLError, OSError):
        raise ValueError(
            f"Source '{source_id}' does not read: its file in the catalog is not "
            "valid YAML"
        ) from None
    if not source:
        raise ValueError(f"Source '{source_id}' is not in the catalog")
    return source


def record_probe(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> DesignPrecheck:
    """Probe the sources of *design_id*, write the record, return it.

    The record replaces an earlier one. Raises ValueError, and writes nothing,
    when the design is missing, names no source, names one the catalog lacks, or
    its analysis has started. A source that cannot be read is no failure: its
    reason is in the record.
    """
    if not SAFE_ID_PATTERN.fullmatch(design_id):
        raise ValueError(f"Invalid design_id '{design_id}': must match [a-zA-Z0-9_-]+")
    base = Path(base_dir)
    ids = _source_ids(design_id, base)
    sources = {i: _catalog_source(i, base) for i in ids}
    root = base.resolve().parent
    config = load_probe_config(base / "config.yaml")
    # No lock while the sources are read: a source may take a long time.
    probes = [probe_source(i, sources[i], root, config=config) for i in ids]
    precheck = DesignPrecheck(
        design_id=design_id,
        probe=DataProbe(source_ids=ids, probed_at=now_jst(), sources=probes),
    )
    with write_lock(base):
        # The design may have changed while the sources were read.
        if _source_ids(design_id, base) != ids:
            raise ValueError(
                f"{design_id}: its source_ids changed while the data was read; "
                "probe again"
            )
        # The figures would be of the old place under the name of the new one.
        if {i: _catalog_source(i, base) for i in ids} != sources:
            raise ValueError(
                f"{design_id}: a source in the catalog changed while the data was "
                "read; probe again"
            )
        atomic_write_yaml(_record_path(design_id, base), precheck_json(precheck))
    return precheck


def precheck_json(precheck: DesignPrecheck) -> dict[str, Any]:
    """*precheck* as the record holds it and ``design_io probe`` prints it.

    An item that says no more than its result (no note, no change) is as short
    as that: four of the five lenses usually agree.
    """
    dumped = precheck.model_dump(mode="json", exclude_none=True)
    if precheck.self_check is not None:
        dumped["self_check"]["items"] = [
            {k: v for k, v in item.items() if v not in ("", [])}
            for item in dumped["self_check"]["items"]
        ]
    return dumped
