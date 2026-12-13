"""The precheck of the data: what the design reads, the record, its writers (ADR-0094).

``record_probe`` reads each source the design names, through ``source_probe``,
and writes what the columns hold to ``.insight/designs/{id}_precheck.yaml``.
The dialogue agent then checks the design itself in five lenses; the pure part
of ``design_io self-check`` is here (what it may be given, the record it makes
from the design before and after its fixes), and ``precheck_reading`` is the one
reader of whether it is done. This module never opens a data source and never
looks inside a ``connection``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from ruamel.yaml import YAMLError

from insight_blueprint.models.common import now_jst
from insight_blueprint.models.design import AnalysisDesign
from insight_blueprint.models.precheck import (
    DataProbe,
    DesignPrecheck,
    FieldChange,
    SelfCheck,
    SelfCheckItem,
    SelfCheckLens,
    SelfCheckResult,
    precheck_digest,
)
from insight_blueprint.validate import analysis_started, validate_schema
from skills._shared._atomic import atomic_write_yaml, write_lock
from skills._shared.config_loader import load_probe_config
from skills._shared.design_files import DEFAULT_BASE_DIR, load_design, read_yaml
from skills._shared.ids import SAFE_ID_PATTERN
from skills._shared.source_probe import probe_source


def record_path(design_id: str, base_dir: Path) -> Path:
    return Path(base_dir) / "designs" / f"{design_id}_precheck.yaml"


def before_analysis(design_id: str, data: dict) -> AnalysisDesign:
    """*data*, the file of *design_id*, as it validates; refuses a design the precheck is not for."""
    if not data:
        raise ValueError(f"Design '{design_id}' not found")
    design = validate_schema(data)
    if analysis_started(design):
        raise ValueError(
            f"{design_id}: the analysis has started; the precheck is of the data "
            "before it"
        )
    return design


def _source_ids(design_id: str, base_dir: Path) -> list[str]:
    """The sources of the design, each once; refuses a design the precheck is not for."""
    design = before_analysis(design_id, load_design(design_id, base_dir))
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

    The record replaces an earlier one's probe and keeps its self-check, which is
    then older than the probe: the reading is stale until it is done again.
    Raises ValueError, and writes nothing, when the design is missing, names no
    source, names one the catalog lacks, or its analysis has started. An earlier
    record that does not read is replaced whole. A source that cannot be read is
    no failure: its reason is in the record.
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
        # Read in this lock, so a self-check made while the sources were read is
        # kept. A record that does not read holds nothing to keep: it is replaced,
        # as the reading says (no record, probe first).
        try:
            earlier = load_precheck(design_id, base)
        except ValueError:
            earlier = None
        precheck = DesignPrecheck(
            design_id=design_id,
            # The time is taken in the lock: a self-check written before this
            # probe is older than it, and reads as stale.
            probe=DataProbe(source_ids=ids, probed_at=now_jst(), sources=probes),
            self_check=earlier.self_check if earlier else None,
        )
        atomic_write_yaml(record_path(design_id, base), precheck_json(precheck))
    return precheck


def load_precheck(
    design_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> DesignPrecheck | None:
    """The record of *design_id* as on file; None when there is none.

    Raises ValueError for a file that is a link or does not read as the record
    of this design. Nothing of the file is quoted. ``record_probe`` replaces such
    a file.
    """
    path = record_path(design_id, Path(base_dir))
    if not path.exists() and not path.is_symlink():
        return None
    try:
        if path.is_symlink():
            raise ValueError("a link is not read")
        record = DesignPrecheck.model_validate(read_yaml(path))
        if record.design_id != design_id:
            raise ValueError("the record is of another design")
    except (ValueError, YAMLError, OSError):
        raise ValueError(
            f"{path.name} does not read as the record of a precheck: run "
            f"design_io probe --id {design_id} to write it again (the self-check "
            "and the fixes it held are not kept)"
        ) from None
    return record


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


# What a self-check may change in the design: the fields its five lenses read.
# ``status``, ``id`` and the marks of the analysis are not here, so a fix cannot
# move the design along or hide that it started.
FIXABLE_FIELDS = (
    "title",
    "hypothesis_statement",
    "hypothesis_background",
    "exploration_question",
    "exploration_background",
    "metrics",
    "explanatory",
    "chart",
    "source_ids",
    "methodology",
    "data_scope",
)


class ItemGiven(BaseModel):
    """One lens as the agent gives it: no before, after or mark, which are read."""

    model_config = ConfigDict(extra="forbid")

    lens: SelfCheckLens
    result: SelfCheckResult
    note: str = ""
    # Field -> its new whole value, the shape ``design_io update`` takes.
    changes: dict[str, Any] = {}


class SelfCheckGiven(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ItemGiven]


def parse_self_check(payload: object) -> list[ItemGiven]:
    """The items of a payload of ``design_io self-check``; refuses what it may not hold.

    Which lenses are given, each once, is the rule of ``SelfCheck``, checked
    when the record is made.
    """
    if not isinstance(payload, dict):
        raise ValueError("payload: give a JSON object with items")
    items = SelfCheckGiven.model_validate(payload).items
    named: dict[str, str] = {}
    for item in items:
        if item.changes and item.result != "fixed":
            raise ValueError(
                f"changes: {item.lens.value} is {item.result}, so give no changes: "
                "only a fixed lens does"
            )
        if item.result == "fixed" and not item.changes:
            raise ValueError(
                f"changes: {item.lens.value} is fixed, so give the new value of "
                "each field it changed"
            )
        for field in item.changes:
            if field not in FIXABLE_FIELDS:
                raise ValueError(
                    f"changes: {field} is not a field a self-check fixes "
                    f"({', '.join(FIXABLE_FIELDS)})"
                )
            if field in named:
                raise ValueError(
                    f"changes: {field} is named under {named[field]} and "
                    f"{item.lens.value}: fix it under one lens"
                )
            named[field] = item.lens.value
    return items


def merged_changes(items: Iterable[ItemGiven]) -> dict[str, Any]:
    """The changes of every item as one mapping, the shape ``design_io update`` takes."""
    return {field: v for item in items for field, v in item.changes.items()}


def field_changes(
    before: Mapping[str, object], after: Mapping[str, object], fields: Iterable[str]
) -> list[FieldChange]:
    """What *fields* moved between two designs as they validate.

    A field that holds a mapping on both sides is one change for each key that
    differs (``data_scope.population``), so a record says which sentence was
    reworded and not only that the scope was.
    """
    out: list[FieldChange] = []
    for field in fields:
        was, now = before.get(field), after.get(field)
        if isinstance(was, Mapping) and isinstance(now, Mapping):
            out += [
                FieldChange(
                    field=f"{field}.{key}", before=was.get(key), after=now.get(key)
                )
                for key in dict.fromkeys([*was, *now])
                if was.get(key) != now.get(key)
            ]
        elif was != now:
            out.append(FieldChange(field=field, before=was, after=now))
    return out


def self_checked(
    earlier: DesignPrecheck,
    items: Sequence[ItemGiven],
    before: Mapping[str, object],
    after: Mapping[str, object],
    checked_at: datetime,
) -> DesignPrecheck:
    """*earlier* with its self-check made again over the design *before* and *after* the fixes.

    The result and the note are those given now. The changes of an earlier
    self-check are kept under their lens and the new ones follow them: a fix
    does not leave the record because the next self-check agrees. Both designs
    are as they validate (``AnalysisDesign.model_dump(mode="json")``).
    """
    kept = (
        {item.lens: item.changes for item in earlier.self_check.items}
        if earlier.self_check
        else {}
    )
    made: list[SelfCheckItem] = []
    for item in sorted(items, key=lambda i: list(SelfCheckLens).index(i.lens)):
        new = field_changes(before, after, item.changes)
        if item.result == "fixed" and not new:
            raise ValueError(
                f"changes: {item.lens.value} is fixed, but every field it names "
                "is as it was"
            )
        made.append(
            SelfCheckItem(
                lens=item.lens,
                result=item.result,
                note=item.note,
                changes=[*kept.get(item.lens, []), *new],
            )
        )
    return DesignPrecheck(
        design_id=earlier.design_id,
        probe=earlier.probe,
        self_check=SelfCheck(
            design_digest=precheck_digest(after), checked_at=checked_at, items=made
        ),
    )


@dataclass(frozen=True)
class PrecheckReading:
    """Whether the precheck of one design is done for the design as it is now.

    ``precheck_reading`` and ``self_check_design`` are its makers. The tree
    handover and the page read it from there.
    """

    design_id: str
    state: Literal["no_record", "no_self_check", "stale", "done"]
    # No record, or a probe of other sources than the design names now.
    needs_probe: bool
    # Whether a fix moved what the data has to hold; false without a record.
    scope_changed: bool
    precheck: DesignPrecheck | None


def reading_of(
    design_id: str, design: Mapping[str, object], precheck: DesignPrecheck | None
) -> PrecheckReading:
    """*precheck* read against *design*, the file as read."""
    if precheck is None:
        return PrecheckReading(design_id, "no_record", True, False, None)
    return PrecheckReading(
        design_id,
        precheck.reading(design),
        not precheck.reads_sources_of(design),
        precheck.scope_changed(),
        precheck,
    )


def precheck_reading(
    design_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> PrecheckReading:
    """Whether the self-check of *design_id* is done for its design as it is now.

    A record that does not read is no record. Raises ValueError for an id that
    is not one and for a design that is not there.
    """
    if not SAFE_ID_PATTERN.fullmatch(design_id):
        raise ValueError(f"Invalid design_id '{design_id}': must match [a-zA-Z0-9_-]+")
    design = load_design(design_id, base_dir)
    if not design:
        raise ValueError(f"Design '{design_id}' not found")
    try:
        precheck = load_precheck(design_id, base_dir)
    except ValueError:
        precheck = None
    return reading_of(design_id, design, precheck)


def reading_json(reading: PrecheckReading) -> dict[str, Any]:
    """*reading* as ``design_io self-check`` prints it; ``record`` is the file as it is."""
    return {
        "design_id": reading.design_id,
        "state": reading.state,
        "needs_probe": reading.needs_probe,
        "scope_changed": reading.scope_changed,
        "record": precheck_json(reading.precheck) if reading.precheck else None,
    }
