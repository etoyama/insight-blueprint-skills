"""The check of the computation: what the code looks at, the record, its reader (ADR-0070).

A check tells whether the notebook computed what its design says. The code
decides four subjects here: the metrics, the figures and the order of the cells
from the design, the verdict and the notebook, and the invariants from the
record of the runs (Epic 41, ``check_invariants``). A reader (a check agent, or
the same session) answers the others and ``record_check`` takes them as given.

``check_reading`` is the one place that tells whether the check of a design is
done: the analysis note, the tree page and the skills all read it from here.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ruamel.yaml import YAMLError

from insight_blueprint.models.check import (
    CODE_SUBJECTS,
    CheckItem,
    CheckResult,
    CheckSubject,
    DesignCheck,
    design_digest,
    file_digest,
)
from insight_blueprint.models.design import TERMINAL_STATUSES, AnalysisDesign
from insight_blueprint.models.run import RunLog
from insight_blueprint.validate import validate_schema
from skills._shared._atomic import atomic_write_yaml, write_lock
from skills._shared.check_invariants import invariants_item, not_run_again_item
from skills._shared.design_files import DEFAULT_BASE_DIR, load_design, read_yaml
from skills._shared.design_note_check import (
    CHECK_SUBJECT_WORDS,
    NoteCheck,
    check_summary,
    difference_line,
)
from skills._shared.design_run import base_run_now, load_runs
from skills._shared.ids import SAFE_ID_PATTERN
from skills._shared.notebook_files import (
    CONTRACT_CELLS,
    is_own_file,
    notebook_cells,
    notebook_path,
    notebooks_dir,
    parse_verdict,
    read_own_bytes,
    text_of,
    verdict_figures,
    verdict_metrics,
    verdict_path,
)

# The cells a difference the code finds is read in: the metrics are named where
# ``results`` is built, the figures where they are saved.
_METRICS_CELL = "analysis"
_FIGURES_CELL = "viz"


def _named(names: list[str]) -> str:
    return "".join(f"「{name}」" for name in names)


def _metrics_item(design: AnalysisDesign, verdict: dict) -> CheckItem:
    """A metric is the same one when the verdict names it by the design's ``target``."""
    designed = list(dict.fromkeys(metric.target for metric in design.metrics))
    written = [name for name, _ in verdict_metrics(verdict)]
    missing = [name for name in designed if name not in written]
    added = [name for name in written if name not in designed]
    if not missing and not added:
        return CheckItem(subject=CheckSubject.metrics, result=CheckResult.agrees)
    note = ""
    if missing:
        note += (
            f"分析設計の指標{_named(missing)}が、"
            "分析コードの出した結果に同じ名前で無い。"
        )
    if added:
        note += f"分析コードの出した結果の指標{_named(added)}が、分析設計に無い。"
    return CheckItem(
        subject=CheckSubject.metrics,
        result=CheckResult.differs,
        note=note,
        cell=_METRICS_CELL,
    )


def _figures_item(design: AnalysisDesign, verdict: dict, notebooks: Path) -> CheckItem:
    # A figure the note cannot show is not one the notebook drew.
    drawn = len(verdict_figures(verdict, notebooks))
    specified = len(design.chart)
    if drawn == specified:
        return CheckItem(subject=CheckSubject.figures, result=CheckResult.agrees)
    return CheckItem(
        subject=CheckSubject.figures,
        result=CheckResult.differs,
        note=(
            f"分析コードの出した図は {drawn} 枚、分析設計の図の仕様は {specified} 枚。"
        ),
        cell=_FIGURES_CELL,
    )


def _cells_item(notebook: str | None) -> CheckItem:
    if notebook is None:
        return CheckItem(
            subject=CheckSubject.cells,
            result=CheckResult.not_checkable,
            note="分析コードのファイルが無いか、読めない。",
        )
    # The cut of the analysis note is the one reading of the contract's shape.
    if notebook_cells(notebook) is not None:
        return CheckItem(subject=CheckSubject.cells, result=CheckResult.agrees)
    return CheckItem(
        subject=CheckSubject.cells,
        result=CheckResult.differs,
        note=(
            "分析コードの区切りが、決まりの7つ"
            f"（{'、'.join(CONTRACT_CELLS)}）の並びになっていない。"
        ),
    )


def code_items(
    design: AnalysisDesign,
    verdict: dict,
    notebook: str | None,
    notebooks: Path,
    *,
    log: RunLog | None,
    current: bool,
    code_current: bool,
) -> list[CheckItem]:
    """The subjects the code decides (``CODE_SUBJECTS``), from what is on file.

    *notebook* is the text of the notebook, or None when there is none to read;
    *notebooks* is the folder that holds the figures the verdict lists. The
    metrics and the figures are those the analysis note shows (``notebook_files``).
    *log* is the record of the runs, and *current* whether its latest run ran
    the files as they are now (``RunLog.is_current``); *code_current* whether
    it ran the notebook and the design as they are now (``RunLog.runs_code``).
    """
    return [
        _metrics_item(design, verdict),
        _figures_item(design, verdict, notebooks),
        _cells_item(notebook),
        invariants_item(design, log, current=current, code_current=code_current),
    ]


def _runs_now(
    design_id: str,
    base_dir: Path,
    verdict: bytes | None,
    design: dict,
    notebook: bytes | None,
) -> tuple[RunLog | None, bool, bool]:
    """The record of the runs, whether its latest run ran these files, and these code files."""
    log = load_runs(design_id, base_dir)
    if log is None:
        return None, False, False
    return (
        log,
        log.is_current(verdict=verdict, notebook=notebook, design=design),
        log.runs_code(notebook=notebook, design=design),
    )


def invariants_now(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> CheckItem:
    """The item of the invariants of *design_id*, for its files as they are now.

    What ``record_check`` would write for it at this moment, read the same way
    (``check_invariants.invariants_item``). Writes nothing.
    """
    return _invariants_reading(design_id, base_dir)[0]


def invariants_before_a_conclusion(
    design_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> CheckItem:
    """``invariants_now``, or the run again a conclusion still waits on (ADR-0104).

    A delegated conclusion is refused on it (``tree_delegation``, US-2 AC 6),
    so the refusal and the check never read a run apart: the check runs the
    notebook again first, so a run of these files with layer D not run again
    yet has had no check since.
    """
    item, log = _invariants_reading(design_id, base_dir)
    if item.result is CheckResult.differs:
        return item
    waits = not_run_again_item(log)
    return item if waits is None else waits


def _invariants_reading(
    design_id: str, base_dir: Path
) -> tuple[CheckItem, RunLog | None]:
    """The item of the invariants, and the record of the runs it read once."""
    data = load_design(design_id, base_dir)
    if not data:
        raise ValueError(f"Design '{design_id}' not found")
    verdict = read_own_bytes(verdict_path(design_id, base_dir))
    notebook = read_own_bytes(notebook_path(design_id, base_dir))
    log, current, code_current = _runs_now(design_id, base_dir, verdict, data, notebook)
    item = invariants_item(
        validate_schema(data), log, current=current, code_current=code_current
    )
    return item, log


def _latest_run(log: RunLog | None) -> int | None:
    """The number of the latest run on record; None without one."""
    latest = None if log is None else log.latest()
    return None if latest is None else latest.number


@dataclass(frozen=True)
class CheckReading:
    """Whether the check of one design is done for the files as they are now.

    ``check_reading`` and ``record_check`` are its only makers. The digests
    name the verdict, the design and the notebook there now; a reader sends
    them back with its items. *check* is the record only when it remembers
    these very files; a check of others says nothing of these, so it is not
    held.
    """

    design_id: str
    has_verdict: bool
    verdict_digest: str | None  # None without a verdict that reads
    design_digest: str | None = None  # None without a design that reads
    notebook_digest: str | None = None  # None without a notebook
    check: DesignCheck | None = None
    # A design that ended is not checked (/analysis-reflection Step 2): the
    # screens leave out a check that will never come.
    ended: bool = False
    # The latest run keeps a run before a fix as its base (``design_io run``).
    has_base_run: bool = False

    @property
    def checked(self) -> bool:
        return self.check is not None


def _record_path(design_id: str, base_dir: Path) -> Path:
    return Path(base_dir) / "designs" / f"{design_id}_check.yaml"


def _reader_items(payload: dict) -> list[CheckItem]:
    """The items of the reader; the subjects of the code are refused.

    Which subjects a check holds for its design is the rule of ``DesignCheck``.
    """
    given = payload.get("items")
    if not isinstance(given, list):
        raise ValueError("items: give the list of the subjects the reader checked")
    items = [CheckItem.model_validate(item) for item in given]
    of_the_code = [i.subject.value for i in items if i.subject in CODE_SUBJECTS]
    if of_the_code:
        raise ValueError(
            f"items: {', '.join(of_the_code)} are decided by design_io check itself; "
            "leave them out"
        )
    return items


# What a reader names the files it read by, as ``design_io checked`` gave them.
_READ_AS = ("verdict_digest", "design_digest", "notebook_digest")


def _digests(
    verdict: bytes, design: dict, notebook: bytes | None
) -> dict[str, str | None]:
    return {
        "verdict_digest": file_digest(verdict),
        "design_digest": design_digest(design),
        "notebook_digest": None if notebook is None else file_digest(notebook),
    }


def _refuse_what_was_not_read(
    design_id: str, payload: dict, now: dict[str, str | None]
) -> None:
    """Refuse a reading of other files than these; ``notebook_digest`` is null without one."""
    for key in _READ_AS:
        # A notebook that is not there is named null; the other two always exist.
        if key not in payload or (key != "notebook_digest" and not payload[key]):
            raise ValueError(
                f"{key}: name what the reader read, as design_io checked gave it "
                "before the reading"
            )
        if payload[key] != now[key]:
            raise ValueError(
                f"what the reader read of {design_id} changed since it was read "
                f"({key} differs): read it again, then check"
            )


def record_check(
    design_id: str, payload: dict, base_dir: Path = DEFAULT_BASE_DIR
) -> CheckReading:
    """Write the check of *design_id* for its verdict as it is now; return its reading.

    *payload* holds ``checked_by``, the ``items`` a reader answered and the
    digests of the files it read, as ``check_reading`` gave them. The subjects
    of the code are decided here, at the moment of the write, from the notebook
    the reader read. The
    record replaces an earlier one. Neither the design nor its journal is
    written. Raises ValueError, and writes nothing, when the design or its
    verdict is missing or the items are not the ones a reader answers.
    """
    if not isinstance(payload, dict):
        raise ValueError("payload: give a JSON object with checked_by and items")
    with write_lock(base_dir):
        data = load_design(design_id, base_dir)
        if not data:
            raise ValueError(f"Design '{design_id}' not found")
        design = validate_schema(data)
        where = verdict_path(design_id, base_dir)
        verdict_bytes = read_own_bytes(where)
        if verdict_bytes is None:
            raise ValueError(
                f"{design_id} has no verdict: there is no computation to check yet"
            )
        verdict = parse_verdict(verdict_bytes, where.name)
        notebook_bytes = read_own_bytes(notebook_path(design_id, base_dir))
        now = _digests(verdict_bytes, data, notebook_bytes)
        # The notebook writes its verdict outside this lock, and the design and
        # the notebook may be written meanwhile too, so the reader may have read
        # earlier ones: its answers are taken only for the files as they are now.
        _refuse_what_was_not_read(design_id, payload, now)
        log, current, code_current = _runs_now(
            design_id, base_dir, verdict_bytes, data, notebook_bytes
        )
        latest_run = _latest_run(log)
        items = [
            *_reader_items(payload),
            *code_items(
                design,
                verdict,
                None if notebook_bytes is None else text_of(notebook_bytes),
                notebooks_dir(base_dir),
                log=log,
                current=current,
                code_current=code_current,
            ),
        ]
        order = list(CheckSubject)
        check = DesignCheck.model_validate(
            {
                "design_id": design_id,
                **now,
                "checked_by": payload.get("checked_by"),
                "items": sorted(items, key=lambda item: order.index(item.subject)),
                "judges": design.form().judges,
                "run_number": latest_run,
            }
        )
        record = check.model_dump(mode="json") | {
            "items": [_item(item) for item in check.items]
        }
        atomic_write_yaml(_record_path(design_id, base_dir), record)
        return _reading(design_id, verdict_bytes, data, notebook_bytes, check, log)


def _item(item: CheckItem) -> dict[str, Any]:
    return item.model_dump(mode="json", exclude_defaults=True)


def _shown(item: CheckItem) -> dict[str, Any]:
    # The word of the subject the analysis note shows: the chat shows the same one,
    # and ``line`` is the line the note shows for a difference (ADR-0103).
    return _item(item) | {
        "label": CHECK_SUBJECT_WORDS[item.subject],
        "line": difference_line(item),
    }


def reading_json(reading: CheckReading) -> dict[str, Any]:
    """*reading* as ``design_io checked`` and ``design_io check`` print it.

    ``line`` is the line of the status of the analysis note, and each item
    names its subject in the word of the note (``label``): the chat shows them
    as they are, so the chat and the screens say one check in one way.
    """
    check = reading.check
    return {
        "line": check_summary(NoteCheck.of(reading)),
        "design_id": reading.design_id,
        "has_verdict": reading.has_verdict,
        "verdict_digest": reading.verdict_digest,
        "design_digest": reading.design_digest,
        "notebook_digest": reading.notebook_digest,
        "checked": reading.checked,
        "checked_by": check.checked_by.value if check else None,
        "items": [_shown(i) for i in check.items] if check else [],
        "differences": [_shown(i) for i in check.differences()] if check else [],
        "has_base_run": reading.has_base_run,
    }


def _reading(
    design_id: str,
    verdict: bytes | None,
    design: dict | None,
    notebook: bytes | None,
    check: DesignCheck | None,
    log: RunLog | None,
) -> CheckReading:
    """*design* is the file of the design as read; None when it does not read.

    *log* is the record of the runs as it is now.
    """
    done = (
        check is not None
        and verdict is not None
        and design is not None
        and check.is_current(verdict, design, notebook)
        and (not check.reads_the_runs or check.ran_as_now(_latest_run(log)))
    )
    return CheckReading(
        design_id=design_id,
        has_verdict=verdict is not None,
        verdict_digest=None if verdict is None else file_digest(verdict),
        design_digest=None if design is None else design_digest(design),
        notebook_digest=None if notebook is None else file_digest(notebook),
        # A check of other files says nothing of these, so none of it is shown.
        check=check if done else None,
        ended=_ended(design),
        has_base_run=base_run_now(log) is not None,
    )


_ENDED = frozenset(status.value for status in TERMINAL_STATUSES)


def _ended(design: dict | None) -> bool:
    return design is not None and design.get("status") in _ENDED


def check_reading(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> CheckReading:
    """Whether the check of *design_id* is done for its verdict as it is now.

    The reading holds the check only when a record exists and remembers this
    very verdict, the design as it reads now and the notebook as it is now. A design without a verdict has
    nothing to check (``has_verdict`` false). A record, a design or a verdict
    that does not read is no check.
    """
    if not SAFE_ID_PATTERN.fullmatch(design_id):
        raise ValueError(f"Invalid design_id '{design_id}': must match [a-zA-Z0-9_-]+")
    record = _record_path(design_id, base_dir)
    try:
        # A link is no record of this design: read under the rule of the verdict (#319).
        check = (
            DesignCheck.model_validate(read_yaml(record))
            if is_own_file(record)
            else None
        )
    # Not UTF-8 and a wrong shape are ValueErrors; a folder in its place is an OSError.
    except (ValueError, YAMLError, OSError):
        check = None
    # A record copied from another design is not the check of this one.
    if check is not None and check.design_id != design_id:
        check = None
    try:
        design = load_design(design_id, base_dir)
    except (ValueError, YAMLError, OSError):
        design = None
    try:
        verdict = read_own_bytes(verdict_path(design_id, base_dir))
    # The verdict is there and does not read: there is one, and no check of it is known.
    except OSError:
        return CheckReading(design_id=design_id, has_verdict=True, verdict_digest=None)
    try:
        notebook = read_own_bytes(notebook_path(design_id, base_dir))
    # A notebook that does not read cannot be told from the one checked.
    except OSError:
        notebook, check = None, None
    return _reading(
        design_id,
        verdict,
        design,
        notebook,
        check,
        load_runs(design_id, base_dir),
    )
