"""Server-free YAML I/O for analysis design documents (Epic 3).

Skills call this instead of MCP tools. It replicates the DesignService /
ReviewService behaviour (id generation, timestamps, merge, transition, review
batches) but depends only on modules that survive the server removal (E4):
``insight_blueprint.validate`` (the single validation source) and
``insight_blueprint.models``. All writes go through validation first — the
pre-write hook only guards the Write/Edit tool path, not direct python writes.
The journal and the stage read from it live in ``design_journal``; this module
runs their commands.

Usage from a skill (CLI):
    echo '<json>' | python -m skills._shared.design_io create --base-dir .insight
    echo '{"content": "...", "resolves": [], "delegated": "LIB-J01"}' | python -m \\
        skills._shared.design_io conclude-delegated --id LIB-H01   # the conclusion of a judgment
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any, cast

from pydantic import ValidationError
from ruamel.yaml import YAMLError

from insight_blueprint.models.common import THEME_ID_PATTERN, now_jst
from insight_blueprint.models.design import (
    DECLARED_KEYS,
    AnalysisDesign,
    DesignStatus,
)
from insight_blueprint.models.precheck import (
    DesignPrecheck,
    PrecheckReading,
    precheck_json,
    reading_json,
    reading_of,
)
from insight_blueprint.models.review import BatchComment, ReviewBatch
from insight_blueprint.validate import (
    VALID_TRANSITIONS,
    analysis_started,
    status_move_refusal,
    validate_creation,
    validate_repair,
    validate_schema,
    validate_transition,
    validate_update,
    with_analysis_mark,
)
from skills._shared import (
    design_check,
    design_journal,
    design_precheck,
    design_run,
    tree_delegation,
)
from skills._shared._atomic import as_written, atomic_write_yaml, write_lock
from skills._shared._stdin import read_payload
from skills._shared.design_files import (
    default_base_dir,
    design_number,
    designs_path,
    load_design,
    read_yaml,
    theme_of,
    validate_id,
)
from skills._shared.ids import SAFE_ID_PATTERN as SAFE_ID_PATTERN

# Evaluated here, not imported, so reloading this module re-reads INSIGHT_BASE_DIR.
DEFAULT_BASE_DIR = default_base_dir()


def resolve_base_dir(base_dir: Path) -> Path:
    """Normalize the I/O base and reject an absurd anchor (defense in depth).

    ``INSIGHT_BASE_DIR`` / ``--base-dir`` flow verbatim into every read/write path, so an
    attacker-influenceable value should not be trusted as-is. We only reject genuinely
    absurd anchors (the filesystem root or the bare home dir) rather than enforcing a
    ``.insight`` suffix — the bin wrapper owns that stricter check, and tests / --base-dir
    back-compat legitimately use tmp dirs.
    See docs/adr/0006-plugin-execution-model.md and review-security-epic09.md (M1).
    """
    resolved = base_dir.expanduser().resolve()
    if resolved.parent == resolved:  # filesystem root, e.g. "/"
        raise ValueError(
            f"Invalid base_dir '{base_dir}': resolves to the filesystem root"
        )
    try:
        home = Path.home().resolve()
    except (RuntimeError, OSError):
        home = None
    if home is not None and resolved == home:
        raise ValueError(
            f"Invalid base_dir '{base_dir}': resolves to the home directory"
        )
    return resolved


# Sections a review comment may target. Kept here (not imported from the
# to-be-removed core/reviews.py) so design_io is server-independent.
ALLOWED_TARGET_SECTIONS: set[str] = {
    "exploration_question",
    "exploration_background",
    "hypothesis_statement",
    "hypothesis_background",
    "metrics",
    "explanatory",
    "chart",
    "next_action",
    "referenced_knowledge",
    "methodology",
    "analysis_intent",
    "decision_context",
    # The result, for a review after the analysis (ADR-0054 1).
    "notebook",
    "verdict",
    "figures",
}

_REVIEWABLE = {DesignStatus.in_review, DesignStatus.revision_requested}


# ---------------------------------------------------------------------------
# Design CRUD
# ---------------------------------------------------------------------------


def list_designs(
    base_dir: Path = DEFAULT_BASE_DIR, status: str | None = None
) -> list[dict]:
    """List designs as dicts, sorted by id, optionally filtered by status."""
    designs_dir = designs_path(base_dir)
    if not designs_dir.exists():
        return []
    out: list[dict] = []
    for path in sorted(designs_dir.glob("*_hypothesis.yaml")):
        data = read_yaml(path)
        if not data:
            continue
        if status is None or data.get("status") == status:
            out.append(data)
    return out


def designs_of_theme(
    theme_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> dict[str, dict]:
    """The designs of *theme_id*, keyed by the id in their file name as ``load_design`` knows them.

    A copied design file still carries the id of its source, so the id inside
    the file is not read. Only files of this theme are opened: a broken design
    of another theme must not stop a reader of this one.
    """
    # theme_id goes into a glob and a pattern, so it is checked before any I/O.
    if not THEME_ID_PATTERN.fullmatch(theme_id):
        raise ValueError(f"Invalid theme_id '{theme_id}': must match [A-Z][A-Z0-9]*")
    found: dict[str, dict] = {}
    for path in sorted(designs_path(base_dir).glob(f"{theme_id}-H*_hypothesis.yaml")):
        design_id = path.name.removesuffix("_hypothesis.yaml")
        if theme_of(design_id) == theme_id:
            found[design_id] = read_yaml(path)
    return found


def next_design_id(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> str:
    """Return the next id ``{theme_id}-H{nn}`` using a max-N+1 strategy."""
    if not THEME_ID_PATTERN.fullmatch(theme_id):
        raise ValueError(f"Invalid theme_id '{theme_id}': must match [A-Z][A-Z0-9]*")
    designs_dir = designs_path(base_dir)
    max_n = 0
    if designs_dir.exists():
        for path in designs_dir.glob(f"{theme_id}-H*_hypothesis.yaml"):
            design_id = path.name.removesuffix("_hypothesis.yaml")
            if theme_of(design_id) == theme_id:
                max_n = max(max_n, design_number(design_id) or 0)
    return f"{theme_id}-H{max_n + 1:02d}"


def create_design(
    *,
    title: str,
    hypothesis_statement: str | None = None,
    hypothesis_background: str | None = None,
    exploration_question: str | None = None,
    exploration_background: str | None = None,
    theme_id: str = "DEFAULT",
    parent_id: str | None = None,
    analysis_intent: str = "confirmatory",
    methodology: dict | None = None,
    metrics: list[dict] | None = None,
    explanatory: list[dict] | None = None,
    chart: list[dict] | None = None,
    source_ids: list[str] | None = None,
    next_action: dict | None = None,
    referenced_knowledge: dict[str, list[str]] | None = None,
    decision_context: dict | None = None,
    data_scope: dict | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Create a design document. Validates via validate.py before writing.

    An exploration passes ``exploration_question`` and ``exploration_background``,
    a confirmation ``hypothesis_statement`` and ``hypothesis_background``
    (ADR-0048). Returns the written dict. Raises ValueError (bad theme_id, or a
    form that cannot be created: mixed, a legacy exploration) or pydantic
    ValidationError (schema) without writing on failure.
    """
    with write_lock(base_dir):
        design_id = next_design_id(theme_id, base_dir)
        candidate: dict[str, Any] = {
            "id": design_id,
            "theme_id": theme_id,
            "title": title,
            "exploration_question": exploration_question,
            "exploration_background": exploration_background,
            "hypothesis_statement": hypothesis_statement,
            "hypothesis_background": hypothesis_background,
            "analysis_intent": analysis_intent,
            "parent_id": parent_id,
            "metrics": metrics or [],
            "explanatory": explanatory or [],
            "chart": chart or [],
            "source_ids": source_ids or [],
            "next_action": next_action,
            "referenced_knowledge": referenced_knowledge or {},
            "decision_context": decision_context,
        }
        if methodology is not None:
            candidate["methodology"] = methodology
        if data_scope is not None:
            candidate["data_scope"] = data_scope

        model = validate_schema(candidate)  # raises ValidationError if invalid
        errors = validate_creation(model)
        if errors:
            raise ValueError("; ".join(errors))
        data = model.model_dump(mode="json")
        atomic_write_yaml(designs_path(base_dir) / f"{design_id}_hypothesis.yaml", data)
        return data


def _merge_referenced_knowledge(
    current: dict[str, list[str]], incoming: dict[str, list[str]]
) -> dict[str, list[str]]:
    result = dict(current)
    for key, new_keys in incoming.items():
        result[key] = list(dict.fromkeys([*result.get(key, []), *new_keys]))
    return result


def update_design(
    design_id: str, changes: dict, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Read-merge-write a design. Refreshes updated_at, merges referenced_knowledge.

    Validates schema, the create-path check (intent and form) and the transition
    via validate.py. A field of the other form is dropped by passing it as None.
    Raises ValueError if the design is absent or the change is invalid; nothing
    is written on failure.
    """
    with write_lock(base_dir):
        current = load_design(design_id, base_dir)
        if not current:
            raise ValueError(f"Design '{design_id}' not found")
        return _write_design(
            design_id, current, _updated(design_id, current, changes), base_dir
        )


def _keeping_the_declaration(was: dict, now: dict) -> dict:
    """*now*, with each declared key of *was* it does not pass (ADR-0101 7).

    A scope rewritten in its three sentences alone keeps what it declares; a
    declared key passed as null is removed (the dump drops a None declaration).
    Any other key goes as *now* says.
    """
    kept = {k: was[k] for k in DECLARED_KEYS if k in was and k not in now}
    return {**now, **kept}


def _updated(design_id: str, current: dict, changes: dict) -> dict:
    """*current*, the file of *design_id*, with *changes* merged, validated and ready to write.

    The one place an update is checked: ``update_design`` and ``self_check_design``
    both write what it returns. Raises ValueError if the change is invalid.
    """
    changes = dict(changes)
    if "referenced_knowledge" in changes:
        changes["referenced_knowledge"] = _merge_referenced_knowledge(
            dict(current.get("referenced_knowledge", {})),
            changes["referenced_knowledge"],
        )

    was, now = current.get("data_scope"), changes.get("data_scope")
    if isinstance(was, dict) and isinstance(now, dict):
        changes["data_scope"] = _keeping_the_declaration(was, now)

    merged = {**current, **changes, "updated_at": now_jst().isoformat()}

    model = validate_schema(merged)  # raises ValidationError if invalid
    moves = model.status.value != current.get("status")
    on_disk = _parsed_or_none(current)
    if on_disk is None and moves:
        # Without a readable design there is no form to check the move against.
        raise ValueError(
            f"Design '{design_id}' on disk is invalid: repair it without "
            "changing its status, then transition"
        )
    # A design broken on disk is checked as a new one, so an update may repair
    # it, but it keeps what a started analysis holds.
    if on_disk is None:
        errors = validate_creation(model) + validate_repair(model, current)
    else:
        model = with_analysis_mark(model, on_disk)
        errors = validate_update(model, on_disk)
    if errors:
        raise ValueError("; ".join(errors))
    return model.model_dump(mode="json")


def self_check_design(
    design_id: str, payload: object, base_dir: Path = DEFAULT_BASE_DIR
) -> PrecheckReading:
    """Record the self-check of *design_id*, apply its fixes to the design, return the reading.

    *payload* is ``{"items": [...]}``, one item for each lens (``design_precheck``
    says what an item may hold). The agent gives only the new value of a field;
    the values before and after are read from the design here, so a record cannot
    say what the design did not hold. The fixes are checked as ``update_design``
    checks a change, and the design and the record are written together after
    every check. Raises ValueError, and writes neither, when the payload, a fix,
    the design or the record is refused.
    """
    items = design_precheck.parse_self_check(payload)
    with write_lock(base_dir):
        current = load_design(design_id, base_dir)
        on_disk = design_precheck.before_analysis(design_id, current)
        earlier = design_precheck.load_precheck(design_id, base_dir)
        if earlier is None:
            raise ValueError(
                f"{design_id} has no precheck of the data: run design_io probe "
                f"--id {design_id} first"
            )
        if not earlier.reads_sources_of(current):
            raise ValueError(
                f"{design_id}: the probe read other sources than the design names "
                f"now: run design_io probe --id {design_id} again first"
            )
        changes = design_precheck.merged_changes(items)
        # Written as update writes it; what the design holds as it validates is
        # compared, so a default the file left out is no change.
        # Read as the file will hold it: a text YAML does not keep is compared,
        # and recorded, as what the file gives back.
        data = (
            dict(as_written(_updated(design_id, current, changes)))
            if changes
            else current
        )
        before = on_disk.model_dump(mode="json")
        after = validate_schema(data).model_dump(mode="json")
        precheck = design_precheck.self_checked(
            earlier, items, before, after, now_jst()
        )
        path = design_precheck.record_path(design_id, base_dir)
        contents = precheck_json(precheck)
        # A record that would not read again is as good as none, and the next
        # probe would replace it: refuse it before either file is written.
        DesignPrecheck.model_validate(as_written(contents))
        if changes:
            _write_design(
                design_id, current, data, base_dir, written_first={path: contents}
            )
        else:
            atomic_write_yaml(path, contents)
        return reading_of(design_id, data, precheck)


def _parsed_or_none(data: dict) -> AnalysisDesign | None:
    try:
        return validate_schema(data)
    except ValidationError:
        return None


def transition_status(
    design_id: str, target: str, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Transition a design's status, under the checks an update meets."""
    with write_lock(base_dir):
        current = load_design(design_id, base_dir)
        if not current:
            raise ValueError(f"Design '{design_id}' not found")
        data = _moved(current, validate_schema(current), target)
        return _write_design(design_id, current, data, base_dir)


def _write_design(
    design_id: str,
    current: dict,
    data: dict,
    base_dir: Path,
    written_first: Mapping[Path, dict] | None = None,
) -> dict:
    """Write *data* over *current*, the file of *design_id*: the one way a design is written back.

    A move of the status is refused here, before anything is written, so no
    writer can forget it. A stopped design keeps its status: moving it would
    end an analysis that has no result, and the stop would drop out of the
    stage (ADR-0064 7). One that waits for the analyst does not end: its
    confirmation would drop out unanswered (ADR-0064 1). *written_first* are
    files written just before the design, under the same refusal (the batch
    of a review).
    """
    target = DesignStatus(data["status"])
    if target.value != current.get("status"):
        # The status on disk is checked as stage_reading checks it.
        design_journal.stage_reading(design_id, base_dir, current)
        refused = status_move_refusal(
            design_id,
            current,
            target,
            design_journal.journal_events(design_id, base_dir),
        )
        if refused:
            raise ValueError(refused)
    for path, contents in (written_first or {}).items():
        atomic_write_yaml(path, contents)
    atomic_write_yaml(designs_path(base_dir) / f"{design_id}_hypothesis.yaml", data)
    return data


def _moved(current: dict, on_disk: AnalysisDesign, target: str) -> dict:
    """*current*, read as *on_disk*, moved to *target* and ready to write.

    Raises ValueError if refused.
    """
    validate_transition(on_disk.status, DesignStatus(target), on_disk.form())
    merged = {**current, "status": target, "updated_at": now_jst().isoformat()}
    model = with_analysis_mark(validate_schema(merged), on_disk)
    errors = validate_update(model, on_disk)
    if errors:
        raise ValueError("; ".join(errors))
    return model.model_dump(mode="json")


# ---------------------------------------------------------------------------
# Review batches
# ---------------------------------------------------------------------------


def append_review_batch(
    design_id: str,
    status_after: str,
    comments: list[dict],
    reviewer: str = "analyst",
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Append a review batch to ``{id}_reviews.yaml`` and transition the design.

    Mirrors ReviewService.save_review_batch: validates status is a post-review
    target, the design is reviewable, comments are non-empty with allowed
    target_section, then writes the batch and transitions status.
    """
    target = DesignStatus(status_after)
    if target not in VALID_TRANSITIONS[DesignStatus.in_review]:
        valid = ", ".join(
            sorted(s.value for s in VALID_TRANSITIONS[DesignStatus.in_review])
        )
        raise ValueError(f"Invalid post-review status '{status_after}'. Valid: {valid}")

    if not comments:
        raise ValueError("comments must not be empty")
    for c in comments:
        section = c.get("target_section")
        if section is not None and section not in ALLOWED_TARGET_SECTIONS:
            raise ValueError(
                f"Invalid target_section '{section}'. "
                f"Allowed: {sorted(ALLOWED_TARGET_SECTIONS)}"
            )

    with write_lock(base_dir):
        current = load_design(design_id, base_dir)
        if not current:
            raise ValueError(f"Design '{design_id}' not found")
        if DesignStatus(current["status"]) not in _REVIEWABLE:
            raise ValueError(
                f"Design must be reviewable to save a review batch, "
                f"current status: '{current['status']}'"
            )
        on_disk = validate_schema(current)
        # Moved before the batch is written: a move the design cannot make must
        # not leave a batch behind with the status unchanged.
        moved = _moved(current, on_disk, status_after)

        batch = ReviewBatch(
            id=f"RB-{uuid.uuid4().hex[:8]}",
            design_id=design_id,
            status_after=target,
            reviewer=reviewer,
            comments=[BatchComment(**c) for c in comments],
            # Read before the move: the approval that first enters analyzing
            # writes the mark, yet its review came before the analysis.
            after_analysis_started=analysis_started(on_disk),
        )
        reviews_path = designs_path(base_dir) / f"{design_id}_reviews.yaml"
        existing = read_yaml(reviews_path)
        batches = [*existing.get("batches", []), batch.model_dump(mode="json")]
        _write_design(
            design_id,
            current,
            moved,
            base_dir,
            written_first={reviews_path: {**existing, "batches": batches}},
        )
        return batch.model_dump(mode="json")


def list_review_batches(
    design_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> list[dict]:
    """The review batches of ``{id}_reviews.yaml``, newest first, each as written.

    The one reader of the file (#254): ``list-reviews`` and the analysis note
    read the same batches in the same order. A line that is not a batch, and a
    comment that says nothing, are skipped, and so is a batch left with no
    comment. Newest first is by the ISO text of ``created_at`` (an unquoted
    time loads as a datetime); batches of the same time keep the file's order.
    Raises ValueError for a link in place of the file, which is never read.
    """
    validate_id(design_id)
    path = designs_path(base_dir) / f"{design_id}_reviews.yaml"
    if path.is_symlink():
        raise ValueError(f"{path.name}: a link is not read")
    entries = read_yaml(path).get("batches")
    if not isinstance(entries, list):
        return []
    batches = [b for b in map(_review_batch_as_written, entries) if b is not None]
    return sorted(batches, key=lambda b: b["created_at"], reverse=True)


def _review_batch_as_written(entry: object) -> dict | None:
    """*entry* with its readable comments and its time as text; None when none is left."""
    if not isinstance(entry, dict):
        return None
    batch = cast(dict[str, object], entry)
    listed = batch.get("comments")
    if not isinstance(listed, list):
        return None
    comments = [dict(cast(dict[str, object], c)) for c in listed if _says_something(c)]
    if not comments:
        return None
    created_at = batch.get("created_at")
    return {
        **batch,
        "created_at": "" if created_at is None else _iso_text(created_at),
        "comments": comments,
    }


def _says_something(comment: object) -> bool:
    if not isinstance(comment, dict):
        return False
    fields = cast(dict[str, object], comment)
    text = fields.get("comment")
    if not isinstance(text, str) or not text.strip():
        return False
    try:  # A target that holds itself has no JSON form to print.
        json.dumps(fields.get("target_content"), default=str)
    except ValueError:
        return False
    return True


def _iso_text(value: object) -> str:
    return value.isoformat() if isinstance(value, datetime | date) else str(value)


# ---------------------------------------------------------------------------
# CLI — thin entry point for skills (JSON in/out via stdin/stdout)
# ---------------------------------------------------------------------------


def not_used_yet(
    design_id: str,
    reason: str | None,
    base_dir: Path = DEFAULT_BASE_DIR,
    *,
    delegated: str | None = None,
) -> dict:
    """Record why the result of *design_id* is not used yet (``design_journal.not_used_yet``).

    With *delegated*, the judgment of ``endings`` it names is checked in the
    lock of the write (ADR-0089 3).
    """
    return design_journal.not_used_yet(
        design_id,
        reason,
        base_dir,
        delegated=delegated,
        require_mark=lambda judgment_id: tree_delegation.require_endings_judgment(
            design_id, judgment_id, base_dir
        ),
    )


def conclude_delegated(
    design_id: str,
    content: str | None,
    *,
    delegated: str | None,
    resolves: Sequence[str] = (),
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Record the conclusion a delegated judgment came to (``design_journal.conclude_delegated``).

    The judgment is checked in the lock of the write: it holds a result
    review that passed, and no result is newer than it (ADR-0089); and the
    item of the invariants of the check does not differ now (ADR-0103).
    """
    return design_journal.conclude_delegated(
        design_id,
        content,
        delegated=delegated,
        resolves=resolves,
        base_dir=base_dir,
        require_mark=lambda judgment_id: tree_delegation.require_conclusion_mark(
            design_id, judgment_id, base_dir
        ),
    )


def _review_batch(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    status_after = args.status or payload.get("status_after")
    if not status_after:
        raise ValueError("review-batch requires --status or payload.status_after")
    return append_review_batch(
        args.id,
        status_after=status_after,
        comments=payload.get("comments", []),
        reviewer=payload.get("reviewer", "analyst"),
        base_dir=base,
    )


def _check(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    if args.command == "checked":
        reading = design_check.check_reading(args.id, base)
    else:
        reading = design_check.record_check(args.id, payload, base)
    return design_check.reading_json(reading)


def _probe(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    # The command takes the id of the design and nothing else: no query, column
    # or filter can reach the data (ADR-0094 2).
    if not args.id:
        raise ValueError("probe requires --id")
    if args.target is not None or args.status is not None:
        raise ValueError("probe takes --id only")
    return precheck_json(design_precheck.record_probe(args.id, base))


def _run(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    if not args.id:
        raise ValueError("run requires --id")
    if args.target is not None or args.status is not None:
        raise ValueError("run takes --id only")
    return design_run.run_notebook(args.id, base_dir=base)


def _run_again(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    if not args.id:
        raise ValueError("run-again requires --id")
    if args.target is not None or args.status is not None:
        raise ValueError("run-again takes --id only")
    return design_run.run_again(args.id, base_dir=base)


def _self_check(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    if not args.id:
        raise ValueError("self-check requires --id")
    if args.target is not None or args.status is not None:
        raise ValueError("self-check takes --id and the items on stdin only")
    return reading_json(self_check_design(args.id, payload, base))


_Handler = Callable[[argparse.Namespace, Path, dict], Any]

# name -> (handler, whether the command reads a JSON payload from stdin)
_COMMANDS: dict[str, tuple[_Handler, bool]] = {
    "create": (lambda a, base, p: create_design(base_dir=base, **p), True),
    "update": (lambda a, base, p: update_design(a.id, p, base_dir=base), True),
    "transition": (
        lambda a, base, p: transition_status(a.id, a.target, base_dir=base),
        False,
    ),
    "get": (lambda a, base, p: load_design(a.id, base_dir=base), False),
    "list": (lambda a, base, p: list_designs(base_dir=base, status=a.status), False),
    "review-batch": (_review_batch, True),
    "ask-analyst": (
        lambda a, base, p: design_journal.ask_analyst(
            a.id, p.get("content"), base_dir=base
        ),
        True,
    ),
    "answer-analyst": (
        lambda a, base, p: design_journal.answer_analyst(
            a.id, p.get("answers"), p.get("content"), base_dir=base
        ),
        True,
    ),
    "stop": (
        lambda a, base, p: design_journal.stop_analysis(
            a.id, p.get("content"), base_dir=base
        ),
        True,
    ),
    "not-used-yet": (
        lambda a, base, p: not_used_yet(
            a.id, p.get("content"), base_dir=base, delegated=p.get("delegated")
        ),
        True,
    ),
    # The conclusion of a delegated judgment (ADR-0086 5): the only writer of
    # a conclusion that holds the mark.
    "conclude-delegated": (
        lambda a, base, p: conclude_delegated(
            a.id,
            p.get("content"),
            delegated=p.get("delegated"),
            resolves=p.get("resolves") or (),
            base_dir=base,
        ),
        True,
    ),
    "stage": (
        lambda a, base, p: design_journal.stage_report(a.id, base_dir=base),
        False,
    ),
    # The check of the computation (ADR-0070): the only writer of its record,
    # and the reader of whether it is done for the verdict as it is now.
    "check": (_check, True),
    "checked": (_check, False),
    # The precheck of the data (ADR-0094): reads the sources of the design, and
    # writes its record. It reads no stdin.
    "probe": (_probe, False),
    # The run of the notebook (ADR-0100): the only writer of the record of the
    # runs. It reads no stdin.
    "run": (_run, False),
    # The run again of layer D (Story 41.10): the same notebook once more, for
    # a design that reads local sources only. It reads no stdin.
    "run-again": (_run_again, False),
    # The self-check of the design against that record, and its fixes (ADR-0095 2):
    # the other writer of the record. It reads the items on stdin.
    "self-check": (_self_check, True),
    "journal-append": (
        lambda a, base, p: design_journal.append_journal_events(
            a.id, p.get("events"), base_dir=base
        ),
        True,
    ),
    "list-reviews": (
        lambda a, base, p: list_review_batches(a.id, base_dir=base),
        False,
    ),
}


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="design_io")
    parser.add_argument("command", choices=list(_COMMANDS))
    parser.add_argument("--base-dir", default=str(DEFAULT_BASE_DIR))
    parser.add_argument("--id", default=None)
    parser.add_argument("--target", default=None)
    parser.add_argument("--status", default=None)
    args = parser.parse_args(argv)
    base = resolve_base_dir(Path(args.base_dir))
    handler, takes_payload = _COMMANDS[args.command]

    try:
        payload = read_payload() if takes_payload else {}
        result = handler(args, base, payload)
    # A refused payload or a file that cannot be read is the caller's to fix, not a
    # crash: the agent may show stderr to the analyst as it is (#318).
    except (ValueError, TypeError, YAMLError, OSError) as exc:
        print(f"design_io: {exc}", file=sys.stderr)
        return 1

    json.dump(result, sys.stdout, ensure_ascii=False, default=str)
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
