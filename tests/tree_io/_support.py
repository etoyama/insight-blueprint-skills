"""Helpers shared by the tests of skills/_shared/tree_io.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from insight_blueprint.models.common import now_jst
from insight_blueprint.models.precheck import SelfCheckLens
from skills._shared import (
    catalog_io,
    design_io,
    design_journal,
    design_precheck,
    tree_io,
)

ROOT_QUESTION = "取り置き期限を延ばす試行をするか"
ALL_GATES = ["handover_check", "endings", "strength", "next_question"]


AIM = {
    "kind": "business",
    "decision_maker": "図書館員",
    "decision": "取り置き期限を延ばす試行を始めるか",
}


def _add(insight: Path, **over: object) -> dict:
    kwargs: dict = {
        "question": "期限切れを一貫して数えられるか",
        "parent_question_id": "LIB-Q01",
        "contribution": "予約取消が混ざると、延長で改善しうる件数が変わる",
        "base_dir": insight,
    }
    kwargs.update(over)
    return tree_io.add_node("LIB", **kwargs)


def _design(insight: Path, theme_id: str = "LIB", parent_id: str | None = None) -> str:
    design = design_io.create_design(
        theme_id=theme_id,
        title="Test",
        hypothesis_statement="X improves Y",
        hypothesis_background="because Z",
        methodology={"method": "OLS"},
        # A confirmation takes a verdict only with its criterion written (ADR-0053).
        metrics=[{"target": "Y", "tier": "primary", "comparison": "Y rises by 5%"}],
        parent_id=parent_id,
        base_dir=insight,
    )
    return design["id"]


def prechecked(insight: Path, design_id: str) -> None:
    """Run the precheck of *design_id* with no mismatch found.

    ``tree_io judge`` takes a design into a check before handing over only
    once its precheck is done. The design is given one synthetic source to
    read, since a design that names none cannot be probed.
    """
    data = insight.parent / "data" / "lib_checked.csv"
    if not data.exists():
        data.parent.mkdir(exist_ok=True)
        data.write_text("hold_id,ready_on\n1,2025-04-01\n2,2025-10-01\n", "utf-8")
        catalog_io.create_source(
            id="lib_checked",
            name="lib_checked",
            type="csv",
            description="a synthetic source",
            connection={"type": "csv", "file_path": "data/lib_checked.csv"},
            base_dir=insight,
        )
    design_io.update_design(design_id, {"source_ids": ["lib_checked"]}, insight)
    design_precheck.record_probe(design_id, insight)
    items = [{"lens": lens.value, "result": "agrees"} for lens in SelfCheckLens]
    design_io.self_check_design(design_id, {"items": items}, insight)


def _finish(insight: Path, design_id: str) -> None:
    design_io.transition_status(design_id, "supported", base_dir=insight)


def _derived(insight: Path, parent_id: str) -> str:
    return _design(insight, parent_id=parent_id)


def _linked(insight: Path) -> dict[str, list[str]]:
    nodes = tree_io.load_tree("LIB", base_dir=insight)["nodes"]
    return {n["id"]: n.get("design_ids") or [] for n in nodes}


def _run_cli(insight: Path, *args: str, payload: dict | None = None):
    return subprocess.run(
        [sys.executable, "-m", "skills._shared.tree_io", *args]
        + ["--base-dir", str(insight)],
        input=json.dumps(payload) if payload is not None else "",
        capture_output=True,
        text=True,
    )


def _rendered(insight: Path) -> str:
    return Path(tree_io.render("LIB", base_dir=insight)["path"]).read_text("utf-8")


def _entry(node_id: str, text: str, cite: str = "LIB-H01-E01") -> dict:
    return {
        "node_id": node_id,
        "statements": [{"kind": "claim", "text": text, "cites": [cite]}],
    }


# The review each gate takes before its judgment (ADR-0088, ADR-0089).
_REVIEW_OF_GATE = {
    "handover_check": "design_review",
    "endings": "result_review",
    "strength": "hole_hunt",
}


def passing_checks(gate: str, targets: list[str]) -> list[dict]:
    """A review of each target that found nothing, for a gate that takes one."""
    kind = _REVIEW_OF_GATE.get(gate)
    if kind is None:
        return []
    return [{"kind": kind, "target": t, "points": []} for t in targets]


# A reason with no number, so the check of what a reason states passes.
_REASON = {
    "problem": "どちらにするか決める",
    "options": ["進める", "止める"],
    "deciding_criterion": "記録が支えるほうを採る",
}


def _judgment(
    base: Path,
    gate: str,
    targets: list[str],
    checks: list[dict] | None = None,
    *,
    theme: str = "LIB",
    reason: dict | None = None,
) -> dict:
    """What ``judge`` gives back for a judgment of *gate* on *targets*.

    Each target holds a review that found nothing unless *checks* are given,
    and the reason passes unless another is given.
    """
    from skills._shared.delegation_io import judge

    return judge(
        theme,
        gate=gate,
        targets=targets,
        reason=_REASON if reason is None else reason,
        checks=passing_checks(gate, targets) if checks is None else checks,
        base_dir=base,
    )


def _judged(
    base: Path,
    gate: str,
    targets: list[str],
    checks: list[dict] | None = None,
    *,
    theme: str = "LIB",
    reason: dict | None = None,
) -> str:
    """The id of a judgment ``_judgment`` writes: it must be written."""
    return _judgment(base, gate, targets, checks, theme=theme, reason=reason)["id"]


def _stamped(base: Path, design_ids: list[str]) -> None:
    """Stamp each event of their journals that holds no time with now.

    As ``design_io journal-append`` stamps a run's results: a result with no
    time cannot be shown to be older than a judgment, so it counts as newer.
    """
    for design_id in design_ids:
        journal = design_journal.load_journal(design_id, base)
        for event in journal["events"]:
            event.setdefault("created_at", now_jst().isoformat())
        design_journal.write_journal(design_id, journal, base_dir=base)
