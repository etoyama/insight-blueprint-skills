"""The run of a notebook: the body of ``design_io run`` (Epic 41, ADR-0100).

The command runs the notebook of a design in a subprocess and appends one run
to ``.insight/designs/{id}_runs.yaml``, a record only this command writes. The
notebook of the run a break first showed in is copied to ``{id}_runs_base.py``,
so a later run can be compared with it. It
passes values to the notebook and takes them back through
``insight_blueprint.lineage.channel``, and asks ``invariants`` and ``scan`` what
the run held.
"""

from __future__ import annotations

import ast
import math
import os
import re
import subprocess
import tempfile
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from filelock import FileLock, Timeout
from ruamel.yaml import YAMLError

from insight_blueprint.lineage import channel
from insight_blueprint.models.check import design_digest, file_digest
from insight_blueprint.models.design import AnalysisDesign, MetricTier
from insight_blueprint.models.run import (
    DiffKind,
    PrimarySnapshot,
    RunLog,
    RunRecord,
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
from skills._shared.notebook_files import (
    Number,
    is_own_file,
    notebook_path,
    parse_verdict,
    read_own_bytes,
    text_of,
    verdict_metrics,
    verdict_path,
)
from skills._shared.verdict_table import MetricJudgment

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
# models cannot import skills, so models/run.py spells the words again; a test
# holds the two equal.
_JUDGMENTS = frozenset(word.value for word in MetricJudgment)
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


def classify_diff(before: str, after: str) -> list[DiffKind]:
    """The kinds of difference of the notebook *after* from the base *before*."""
    if before == after:
        return []
    # Story 41.7 tells F1 to F3 apart here; until then every difference is
    # outside the kinds an agent may fix.
    return [DiffKind.outside]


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
    would layer a published copy over the plugin's own source.
    """
    allowed = _allowed_packages(base_dir)
    passed: set[str] = set()
    for name in sorted(_imported(notebook) & allowed.keys()):
        pip = allowed[name]
        if name in DEFAULT_ALLOWLIST or pip in DEFAULT_ALLOWLIST.values():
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


def _parsed_finite(text: str) -> float | None:
    try:
        number = float(text)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _sample_size(text: str) -> int | None:
    try:
        return int(text) if str(int(text)) == text else None
    except ValueError:
        return None


def _snapshot(entry: dict) -> PrimarySnapshot:
    value, judgment, size = (
        entry.get("value"),
        entry.get("judgment"),
        entry.get("sample_size"),
    )
    return PrimarySnapshot(
        value=_parsed_finite(value) if isinstance(value, Number) else None,
        # A verdict is JSON the notebook wrote: a judgment may be a list.
        judgment=judgment
        if isinstance(judgment, str) and judgment in _JUDGMENTS
        else None,
        sample_size=_sample_size(size) if isinstance(size, Number) else None,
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


def _diff_against_base(
    design_id: str, base_dir: Path, text: str
) -> Callable[[RunRecord], Iterable[DiffKind]]:
    def diff(base: RunRecord) -> Iterable[DiffKind]:
        raw = read_own_bytes(base_notebook_path(design_id, base_dir))
        before = text_of(raw) if raw is not None else None
        # A body that is not the one the base run ran cannot be trusted.
        if raw is not None and before is not None:
            if file_digest(raw) == base.notebook_digest:
                return classify_diff(before, text)
        return [DiffKind.outside]

    return diff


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


def run_json(log: RunLog, exit_code: int) -> dict[str, Any]:
    """What ``design_io run`` prints of the latest run of *log*."""
    run = log.runs[-1]
    base_primary = None
    if run.base_run is not None and run.base_run != run.number:
        base = log.run(run.base_run)
        base_primary = [p.model_dump(mode="json") for p in base.primary]
    standing = log.standing()
    return {
        "design_id": log.design_id,
        "run": run.number,
        "exit_code": exit_code,
        "wrote_verdict": run.verdict_digest is not None,
        "closed": run.closed,
        "results": [r.model_dump(mode="json") for r in run.results],
        "broken": [r.model_dump(mode="json") for r in run.broken()],
        "base_run": run.base_run,
        "diff_from_base": [k.value for k in run.diff_from_base],
        "primary": [p.model_dump(mode="json") for p in run.primary],
        "base_primary": base_primary,
        "scan": [s.model_dump(mode="json") for s in run.scan],
        "standing": standing.value if standing else None,
    }


def run_notebook(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict[str, Any]:
    """Run the notebook of *design_id*, append one run to its record, return it.

    Raises ValueError, and writes nothing, for a design that is not there or
    does not validate, a notebook that is missing, a link or not UTF-8, a
    record that does not read, another run of the design under way, and a
    notebook that changed while it ran.
    """
    validate_id(design_id)
    base = Path(base_dir)
    data = load_design(design_id, base)
    if not data:
        raise ValueError(f"Design '{design_id}' not found")
    design = validate_schema(data)
    where, notebook_bytes, text = _notebook_to_run(design_id, base)
    packages = with_packages(text, base)
    verdict_file = verdict_path(design_id, base)

    # Two runs of one design would each read the verdict the other wrote.
    running = FileLock(str(record_path(design_id, base)) + ".run.lock")
    try:
        running.acquire(timeout=0)
    except Timeout:
        raise ValueError(f"{design_id}: another run is under way") from None
    try:
        verdict_before = _mtime(verdict_file)
        # No write lock while the notebook runs: it may run for minutes.
        with tempfile.TemporaryDirectory() as made:
            run_dir = Path(made)
            channel.write_declared(run_dir, design.data_scope)
            exit_code = _launch(
                run_command(where.resolve(), packages),
                cwd=base.resolve().parent,
                env=os.environ | {channel.RUN_DIR_ENV: made},
            )
            capture = channel.read_capture(run_dir)
        # The record names the notebook that ran; uv may take a while to start it.
        if read_own_bytes(where) != notebook_bytes:
            raise ValueError(
                f"{design_id}: the notebook changed or went while it ran, so the run is "
                "not recorded: run it again"
            )
        verdict_bytes, verdict = _written_verdict(verdict_file, verdict_before)

        results = [
            *(capture.declared if capture else []),
            *invariants.evaluate(design, verdict, text, capture),
        ]
        with write_lock(base):
            log = _log_on_file(design_id, base).appended(
                notebook_digest=file_digest(notebook_bytes),
                verdict_digest=None
                if verdict_bytes is None
                else file_digest(verdict_bytes),
                design_digest=design_digest(data),
                closed=capture is not None,
                results=results,
                primary=_primary(design, verdict),
                scan=scan.scan_run(verdict, text, capture),
                # Story 41.7 reads the answer of the analyst here.
                after_answer=False,
                diff=_diff_against_base(design_id, base, text),
            )
            run = log.runs[-1]
            contents = log.model_dump(mode="json")
            # A record that does not read back would block every later run.
            RunLog.model_validate(as_written(contents))
            if run.base_run == run.number:
                atomic_write_bytes(base_notebook_path(design_id, base), notebook_bytes)
            atomic_write_yaml(record_path(design_id, base), contents)
    finally:
        running.release()
    return run_json(log, exit_code)
