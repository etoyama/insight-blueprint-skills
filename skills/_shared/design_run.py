"""The run of a notebook: the body of ``design_io run`` (Epic 41, ADR-0100).

The command runs the notebook of a design in a subprocess and appends one run
to ``.insight/designs/{id}_runs.yaml``, a record only this command writes. The
notebook of the first run that showed a break and wrote its verdict is copied
to ``{id}_runs_base.py``, so a later run can be compared with it. It passes
values to the notebook and takes them back through
``insight_blueprint.lineage.channel``, and asks ``invariants`` and ``scan`` what
the run held.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Generator, Iterable, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import Any

from filelock import FileLock, Timeout
from ruamel.yaml import YAMLError

from insight_blueprint.lineage import channel
from insight_blueprint.models.check import design_digest, file_digest
from insight_blueprint.models.common import now_jst
from insight_blueprint.models.design import AnalysisDesign, MetricTier
from insight_blueprint.models.run import (
    DiffKind,
    InvariantResult,
    PrimarySnapshot,
    RunCapture,
    RunLog,
    RunRecord,
    primary_moved,
)
from insight_blueprint.validate import validate_schema
from skills._shared import invariants, scan
from skills._shared._atomic import (
    as_written,
    atomic_write_bytes,
    atomic_write_yaml,
    write_lock,
)
from skills._shared.design_files import (
    DEFAULT_BASE_DIR,
    designs_path,
    load_design,
    read_yaml,
    validate_id,
    yaml_loader,
)
from skills._shared.design_journal import journal_events
from skills._shared.design_precheck import catalog_source
from skills._shared.diff_kinds import classify_diff, fixable_by
from skills._shared.invariants import AgainKind
from skills._shared.notebook_files import (
    finite_number,
    is_own_file,
    judgment_word,
    notebook_path,
    parse_verdict,
    read_own_bytes,
    text_of,
    verdict_metrics,
    verdict_path,
    whole_count,
)
from skills._shared.source_probe import is_local_source

RUNS_SUFFIX = "_runs.yaml"
BASE_SUFFIX = "_runs_base.py"
PLUGIN_ROOT = Path(__file__).resolve().parents[2]

# The packages the plugin env already ships (notebook-contract.md, "Default
# allowlist"). A test holds this equal to the contract.
DEFAULT_ALLOWLIST = {
    "insight_blueprint": "insight-blueprint-lineage",
    "pandas": "pandas",
    "matplotlib": "matplotlib",
    "numpy": "numpy",
}
# The value goes to ``uv run --with``, which also takes a URL or a path, and an
# option when it starts with ``-``.
_PIP_NAME = re.compile(r"[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?")
# uv reads a value that ends like an archive as a path to one.
_ARCHIVE = (".whl", ".zip", ".gz", ".tgz", ".bz2", ".xz", ".tar", ".egg")


def record_path(design_id: str, base_dir: Path) -> Path:
    return designs_path(base_dir) / f"{design_id}{RUNS_SUFFIX}"


def base_notebook_path(design_id: str, base_dir: Path) -> Path:
    return designs_path(base_dir) / f"{design_id}{BASE_SUFFIX}"


def load_runs(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> RunLog | None:
    """The log of *design_id* as on file; None when it cannot be taken as one.

    None for no record, a link, a file that does not read or validate, and the
    record of another design.
    """
    validate_id(design_id)
    path = record_path(design_id, Path(base_dir))
    try:
        if not is_own_file(path):
            return None
        log = RunLog.model_validate(read_yaml(path))
    # Not UTF-8 and a wrong shape are ValueErrors; a folder in its place is an OSError.
    except (ValueError, YAMLError, OSError):
        return None
    return log if log.design_id == design_id else None


def _imported(source: str) -> set[str]:
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


def _allowed_packages(base_dir: Path) -> dict[str, object]:
    path = Path(base_dir) / "rules" / "package_allowlist.yaml"
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            data = yaml_loader().load(f)
    except (YAMLError, OSError, ValueError) as error:
        # An unreadable file is an error and not a fallback to the default.
        raise ValueError(f"{path.name} cannot be read as YAML") from error
    allowed = data.get("allowed_packages") if isinstance(data, dict) else None
    if not isinstance(allowed, dict):
        raise ValueError(
            f"{path.name} must be a YAML mapping with a mapping under allowed_packages"
        )
    return dict(allowed)


def with_packages(notebook: str, base_dir: Path) -> list[str]:
    """The pip names to pass to ``uv run --with`` for the notebook.

    Those of the project's allowlist the notebook imports. The packages the
    plugin env ships are never passed: ``--with insight-blueprint-lineage``
    would layer a published copy over the plugin's own source. Nor is a
    standard-library module: the contract asks the allowlist to list one the
    notebook imports, and uv finds no package of that name.
    """
    allowed = _allowed_packages(base_dir)
    passed: set[str] = set()
    for name in sorted(_imported(notebook) & allowed.keys()):
        pip = allowed[name]
        if (
            name in DEFAULT_ALLOWLIST
            or pip in DEFAULT_ALLOWLIST.values()
            or name in sys.stdlib_module_names
        ):
            continue
        if (
            not isinstance(pip, str)
            or not _PIP_NAME.fullmatch(pip)
            or pip.lower().endswith(_ARCHIVE)
        ):
            raise ValueError(
                f"allowed_packages: the package of '{name}' is not a package name"
            )
        passed.add(pip)
    return sorted(passed)


def run_command(notebook: Path, packages: Sequence[str]) -> list[str]:
    """The argv that runs *notebook* in the plugin env, as the skills tell it."""
    withs = [arg for pip in packages for arg in ("--with", pip)]
    return [
        "uv",
        "run",
        "--project",
        str(PLUGIN_ROOT),
        "--extra",
        "notebook",
        *withs,
        "python",
        str(notebook),
    ]


def _launch(argv: Sequence[str], cwd: Path, env: dict[str, str]) -> int:
    """Run the notebook; its prints and traceback go to stderr.

    stdout stays alone for the JSON the command prints. File descriptor 2 is
    the stderr of this process whatever ``sys.stderr`` was replaced by.
    """
    return subprocess.run(argv, cwd=cwd, env=env, stdout=2, check=False).returncode


def _snapshot(entry: dict) -> PrimarySnapshot:
    value, judgment, size = (
        entry.get("value"),
        entry.get("judgment"),
        entry.get("sample_size"),
    )
    return PrimarySnapshot(
        value=finite_number(value),
        judgment=judgment_word(judgment),
        sample_size=whole_count(size),
    )


def _primary(
    design: AnalysisDesign, verdict: dict[str, object] | None
) -> list[PrimarySnapshot]:
    """One snapshot per primary metric of the design, in its order.

    A metric the verdict does not name gives an empty snapshot: its place counts.
    """
    if verdict is None:
        return []
    written = dict(verdict_metrics(verdict))
    return [
        _snapshot(written.get(metric.target, {}))
        for metric in design.metrics
        if metric.tier is MetricTier.primary
    ]


def _mtime(path: Path) -> int | None:
    return path.stat().st_mtime_ns if is_own_file(path) else None


def _log_on_file(design_id: str, base_dir: Path) -> RunLog:
    """The record as on file, strictly: a record is never silently replaced."""
    path = record_path(design_id, base_dir)
    if not path.exists() and not path.is_symlink():
        return RunLog(design_id=design_id)
    log = load_runs(design_id, base_dir)
    if log is None:
        raise ValueError(
            f"{path.name} does not read as the record of the runs of {design_id}: "
            "move the file away to start a new record"
        )
    return log


def _joins_hold(capture: RunCapture | None) -> bool:
    """Whether the run shows the joins keep every row of the left table, key by key.

    No join counted is fine: pandas stops the run on a repeated key of the
    right table, so a run that reached the closing call already shows it.
    """
    return capture is not None and all(
        join.duplicated_right_keys == 0 and join.rows_after == join.rows_left
        for join in capture.joins
    )


def _diff_against_base(
    design_id: str, base_dir: Path, text: str, capture: RunCapture | None
) -> Callable[[RunRecord], Iterable[DiffKind]]:
    def diff(base: RunRecord) -> Iterable[DiffKind]:
        raw = read_own_bytes(base_notebook_path(design_id, base_dir))
        before = text_of(raw) if raw is not None else None
        # A body that is not the one the base run ran cannot be trusted.
        if raw is not None and before is not None:
            if file_digest(raw) == base.notebook_digest:
                kinds = classify_diff(before, text)
                # A fix to a join is only F1 when this run shows it kept the rows.
                if DiffKind.F1 in kinds and not _joins_hold(capture):
                    kinds = [DiffKind.outside if k is DiffKind.F1 else k for k in kinds]
                return kinds
        return [DiffKind.outside]

    return diff


def _read_time(value: object) -> datetime | None:
    """The time of a journal event; None when it is not a time with a zone."""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if isinstance(value, datetime) and value.tzinfo is not None:
        return value
    return None


def _answered_since(design_id: str, base_dir: Path, latest: RunRecord | None) -> bool:
    """Whether the analyst answered after the latest run: a ``reflect`` event at or after it.

    A run with no time, or a journal that is missing or does not read, is no
    answer: the base stays, which is the side of keeping the agent's fixes few.
    """
    if latest is None or latest.created_at is None:
        return False
    try:
        events = journal_events(design_id, base_dir)
    except (ValueError, YAMLError, OSError):
        return False
    return any(
        (at := _read_time(event.get("created_at"))) is not None
        and at >= latest.created_at
        for event in events
        if event.get("type") == "reflect"
    )


def _notebook_to_run(design_id: str, base: Path) -> tuple[Path, bytes, str]:
    where = notebook_path(design_id, base)
    if not where.exists() and not where.is_symlink():
        raise ValueError(f"{design_id} has no notebook to run")
    raw = read_own_bytes(where)
    if raw is None:
        raise ValueError(
            f"{design_id}: the notebook is a link or not a file, so it is not run"
        )
    text = text_of(raw)
    if text is None:
        raise ValueError(f"{design_id}: the notebook is not UTF-8")
    return where, raw, text


def _written_verdict(
    path: Path, mtime_before: int | None
) -> tuple[bytes | None, dict[str, object] | None]:
    """The verdict this run wrote, as bytes and as read; (None, None) for none.

    The second is also None for a verdict that does not parse.
    """
    after = _mtime(path)
    raw = read_own_bytes(path) if after not in (None, mtime_before) else None
    if raw is None:
        return None, None
    try:
        return raw, parse_verdict(raw, path.name)
    except ValueError:
        return raw, None


class FixStop(StrEnum):
    """Why an agent must stop fixing and put the base back (US-2 AC 3 and 4)."""

    outside = "outside"
    primary_moved = "primary_moved"
    newly_broken = "newly_broken"
    same_kind_twice = "same_kind_twice"


def _kinds_tried_twice(log: RunLog, run: RunRecord) -> bool:
    """Whether a kind of fix was tried in two notebooks on the base of *run*, up to it."""
    tries = [
        r
        for r in log.runs[: run.number]
        if r.base_run == run.base_run and r.number != r.base_run
    ]
    return any(
        len({r.notebook_digest for r in tries if kind in r.diff_from_base}) >= 2
        for kind in (DiffKind.F1, DiffKind.F2, DiffKind.F3)
    )


def _reasons_of(log: RunLog, base: RunRecord, run: RunRecord) -> set[FixStop]:
    """The reasons one changed notebook on *base* gives to stop fixing."""
    had = {(r.layer, r.kind, r.label) for r in base.broken()}
    return {
        reason
        for reason, holds in (
            (FixStop.outside, DiffKind.outside in run.diff_from_base),
            (FixStop.primary_moved, primary_moved(base, run)),
            (
                FixStop.newly_broken,
                any((r.layer, r.kind, r.label) not in had for r in run.broken()),
            ),
            (
                FixStop.same_kind_twice,
                bool(run.broken()) and _kinds_tried_twice(log, run),
            ),
        )
        if holds
    }


def _is_run_again(run: RunRecord) -> bool:
    """Whether *run* is a run of ``design_io run-again``: it holds what layer D found.

    Only a run again holds a result of layer D other than not checkable, so
    ``RunLog.appended`` and ``check_invariants._not_these`` read the layer
    where this reads the kind.
    """
    return any(r.kind == AgainKind.same_verdict_again for r in run.results)


def stop_fixing(log: RunLog) -> list[FixStop]:
    """The reasons the runs on the base of the latest run give to stop fixing; [] to go on.

    The command decides and prints them, so the agent never weighs the
    conditions in words (FLOW-0027). A reason stays until the base ends:
    the run of the base put back has no difference of its own, and without
    the reasons of the runs before it the agent would start fixing again.
    """
    latest = log.runs[-1]
    if latest.base_run is None:
        return []
    base = log.run(latest.base_run)
    reasons: set[FixStop] = set()
    for run in log.runs:
        # A run again ran the notebook of the run before it: no fix to judge
        # (ADR-0104 4).
        if (
            run.base_run == base.number
            and run.diff_from_base
            and not _is_run_again(run)
        ):
            reasons |= _reasons_of(log, base, run)
    return [reason for reason in FixStop if reason in reasons]


def _broken_json(result: InvariantResult) -> dict[str, Any]:
    kind = fixable_by(result.kind, result.observed)
    return result.model_dump(mode="json") | {"fixable_by": kind and kind.value}


def base_run_now(log: RunLog | None) -> int | None:
    """The base run the latest run on record keeps; None without one.

    The one reading of it: ``design_io run`` prints it as ``base_run`` and the
    check as ``has_base_run`` (ADR-0103 6).
    """
    latest = None if log is None else log.latest()
    return None if latest is None else latest.base_run


def run_json(log: RunLog, exit_code: int) -> dict[str, Any]:
    """What ``design_io run`` prints of the latest run of *log*."""
    run = log.runs[-1]
    base_primary = notebook_is_base = None
    if run.base_run is not None:
        base = log.run(run.base_run)
        notebook_is_base = run.notebook_digest == base.notebook_digest
        if run.base_run != run.number:
            base_primary = [p.model_dump(mode="json") for p in base.primary]
    standing = log.standing()
    return {
        "design_id": log.design_id,
        "run": run.number,
        "exit_code": exit_code,
        "wrote_verdict": run.verdict_digest is not None,
        "closed": run.closed,
        "results": [r.model_dump(mode="json") for r in run.results],
        # Told with each break, not kept: the agent does not match a break to a kind.
        "broken": [_broken_json(r) for r in run.broken()],
        "base_run": base_run_now(log),
        # A difference may come of the design alone: whether there is a
        # notebook to put back is told apart from it.
        "notebook_is_base": notebook_is_base,
        "diff_from_base": [k.value for k in run.diff_from_base],
        "primary": [p.model_dump(mode="json") for p in run.primary],
        "base_primary": base_primary,
        "scan": [s.model_dump(mode="json") for s in run.scan],
        "standing": standing.value if standing else None,
        "stop_fixing": [reason.value for reason in stop_fixing(log)],
    }


class NotRunBecause(StrEnum):
    """Why ``design_io run-again`` ran nothing; the record is left as it is."""

    # A source of the design is not a local file (CSV, DuckDB).
    not_local = "not_local"
    # No run wrote the verdict, the notebook and the design as they are now.
    not_current = "not_current"
    # The verdict on file does not parse: there is nothing to compare with.
    unreadable_verdict = "unreadable_verdict"
    # The latest run is a run again already.
    ran_again = "ran_again"
    # The command refused, as ``design_io run`` would: the reason is told.
    refused = "refused"


@dataclass(frozen=True)
class _Prepared:
    """What a run reads before it starts: the design and the notebook to run."""

    design_id: str
    base: Path
    data: dict
    design: AnalysisDesign
    where: Path
    notebook: bytes
    text: str
    packages: list[str]


def _prepared(design_id: str, base: Path) -> _Prepared:
    validate_id(design_id)
    data = load_design(design_id, base)
    if not data:
        raise ValueError(f"Design '{design_id}' not found")
    design = validate_schema(data)
    where, notebook, text = _notebook_to_run(design_id, base)
    return _Prepared(
        design_id, base, data, design, where, notebook, text, with_packages(text, base)
    )


@contextmanager
def _running(design_id: str, base: Path) -> Generator[None]:
    # Two runs of one design would each read the verdict the other wrote.
    lock = FileLock(str(record_path(design_id, base)) + ".run.lock")
    try:
        lock.acquire(timeout=0)
    except Timeout:
        raise ValueError(f"{design_id}: another run is under way") from None
    try:
        yield
    finally:
        lock.release()


_LayerD = Callable[[dict[str, object] | None], InvariantResult]


def _record(prepared: _Prepared, layer_d: _LayerD) -> tuple[RunLog, int]:
    """Run the notebook and append the run; the caller holds ``_running``.

    *layer_d* gives the result of layer D from the verdict this run wrote.
    """
    design_id, base = prepared.design_id, prepared.base
    verdict_file = verdict_path(design_id, base)
    verdict_before = _mtime(verdict_file)
    # No write lock while the notebook runs: it may run for minutes.
    with tempfile.TemporaryDirectory() as made:
        run_dir = Path(made)
        channel.write_declared(run_dir, prepared.design.data_scope)
        exit_code = _launch(
            run_command(prepared.where.resolve(), prepared.packages),
            cwd=base.resolve().parent,
            env=os.environ | {channel.RUN_DIR_ENV: made},
        )
        capture = channel.read_capture(run_dir)
    # The record names the notebook that ran; uv may take a while to start it.
    if read_own_bytes(prepared.where) != prepared.notebook:
        raise ValueError(
            f"{design_id}: the notebook changed or went while it ran, so the run is "
            "not recorded: run it again"
        )
    verdict_bytes, verdict = _written_verdict(verdict_file, verdict_before)
    results = [
        *(capture.declared if capture else []),
        *invariants.evaluate(prepared.design, verdict, prepared.text, capture),
        layer_d(verdict),
    ]
    with write_lock(base):
        on_file = _log_on_file(design_id, base)
        log = on_file.appended(
            notebook_digest=file_digest(prepared.notebook),
            verdict_digest=None
            if verdict_bytes is None
            else file_digest(verdict_bytes),
            design_digest=design_digest(prepared.data),
            closed=capture is not None,
            results=results,
            primary=_primary(prepared.design, verdict),
            scan=scan.scan_run(verdict, prepared.text, capture),
            after_answer=_answered_since(design_id, base, on_file.latest()),
            diff=_diff_against_base(design_id, base, prepared.text, capture),
            created_at=now_jst(),
        )
        latest = log.runs[-1]
        contents = log.model_dump(mode="json")
        # A record that does not read back would block every later run.
        RunLog.model_validate(as_written(contents))
        if latest.base_run == latest.number:
            atomic_write_bytes(base_notebook_path(design_id, base), prepared.notebook)
        atomic_write_yaml(record_path(design_id, base), contents)
    return log, exit_code


def run_notebook(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict[str, Any]:
    """Run the notebook of *design_id*, append one run to its record, return it.

    Raises ValueError, and writes nothing, for a design that is not there or
    does not validate, a notebook that is missing, a link or not UTF-8, a
    record that does not read, another run of the design under way, and a
    notebook that changed while it ran. The run says layer D is not checked:
    not yet for a design of local sources, never for one of another source.
    """
    base = Path(base_dir)
    prepared = _prepared(design_id, base)
    not_run = (
        AgainKind.not_run_again_yet
        if reads_locally(prepared.design, base)
        else AgainKind.source_not_local
    )
    with _running(design_id, base):
        log, exit_code = _record(prepared, lambda _: invariants.not_run_again(not_run))
    return run_json(log, exit_code)


def run_again(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict[str, Any]:
    """Run the notebook once more on the same input: layer D (US-1 AC 6).

    Only a design whose sources are all local is run again, and only when its
    latest run wrote a verdict that parses and points at the files as they are
    now, and is no run again itself: the new run records whether its verdict is
    that one. Otherwise nothing runs, the record is left as it is, and the JSON
    says why (``not_run_because``), a refusal of ``design_io run`` included, so
    no step reads stderr to tell one case from another.
    """
    base = Path(base_dir)
    try:
        prepared = _prepared(design_id, base)
        if not reads_locally(prepared.design, base):
            return _not_run(design_id, NotRunBecause.not_local)
        with _running(design_id, base):
            before = _verdict_to_compare(prepared)
            if isinstance(before, NotRunBecause):
                return _not_run(design_id, before)
            log, exit_code = _record(prepared, partial(invariants.again_result, before))
    except (ValueError, OSError) as refused:
        return _not_run(design_id, NotRunBecause.refused) | {"refused": str(refused)}
    return run_json(log, exit_code) | {"ran_again": True}


def reads_locally(design: AnalysisDesign, base_dir: Path) -> bool:
    """Whether every source of *design* is a local file (CSV, DuckDB) of the catalog.

    A design that names no source, or a source the catalog does not hold, is
    not: what it reads is not known to cost nothing.
    """
    if not design.source_ids:
        return False
    try:
        sources = [catalog_source(i, base_dir) for i in design.source_ids]
    except ValueError:
        return False
    root = base_dir.resolve().parent
    return all(is_local_source(source, root) for source in sources)


def _not_run(design_id: str, because: NotRunBecause) -> dict[str, Any]:
    return {
        "design_id": design_id,
        "ran_again": False,
        "not_run_because": because.value,
    }


def _verdict_to_compare(prepared: _Prepared) -> dict[str, object] | NotRunBecause:
    """The verdict a run again is compared with, or why there is none to run again."""
    log = load_runs(prepared.design_id, prepared.base)
    path = verdict_path(prepared.design_id, prepared.base)
    raw = read_own_bytes(path)
    latest = None if log is None else log.latest()
    if (
        log is None
        or latest is None
        or raw is None
        or not log.is_current(
            verdict=raw, notebook=prepared.notebook, design=prepared.data
        )
    ):
        return NotRunBecause.not_current
    if _is_run_again(latest):
        return NotRunBecause.ran_again
    try:
        return parse_verdict(raw, path.name)
    except ValueError:
        return NotRunBecause.unreadable_verdict
