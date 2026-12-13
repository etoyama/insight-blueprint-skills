"""YAML I/O for the question tree of a theme (Epic 18, ADR-0024).

The canonical file is ``.insight/themes/{theme_id}_tree.yaml``. Skills call this
instead of writing the file themselves. Every write is checked against the
``QuestionTree`` schema first (``insight_blueprint.validate.validate_tree_schema``):
the pre-write hook only guards the Write/Edit tool path, not direct python writes.
Each writer holds ``write_lock`` from reading the tree to writing it back
(ADR-0062), so two writers at once never lose each other's change.

A round of answers (``answer``, ``check_draft``, ``changes``) lives in ``tree_round``,
and the check-then-save every writer uses in ``tree_write`` (ADR-0099).

Progress is never written. What is derived from the tree (``progress``,
``position``, ``changes_of``, ``handover``, the generated view ``render`` writes) lives in
``tree_read``; the CLI here runs those commands too.

Usage from a skill (CLI):
    echo '<json>' | python -m skills._shared.tree_io create --base-dir .insight
    echo '{"answers": [...]}' | python -m skills._shared.tree_io answer --theme LIB
    echo '{"answers": [...]}' | python -m skills._shared.tree_io answer --theme LIB \\
        --dry-run   # the same check, and nothing is written
    echo '{"round": 2, "choices": {"1": "stated"}}' | python -m skills._shared.tree_io \\
        confirm --theme LIB   # the answers chosen on the screen; --dry-run writes nothing
    python -m skills._shared.tree_io render --design LIB-H01   # the analysis note
    python -m skills._shared.tree_io render --theme LIB --upload   # the page to upload
    python -m skills._shared.tree_io chat --theme LIB   # the strength screen as chat text
    echo '{"round": 2, "choices": {"1": "stated"}}' | python -m skills._shared.tree_io \\
        chat --theme LIB --with-reply   # the proposal, once the analyst has chosen
    python -m skills._shared.tree_io changes --theme LIB   # what each answer changed
    echo '{"kind": "deepen", "node_id": "LIB-Q02", "reason": "...", "delegated": "LIB-J01"}' | \\
        python -m skills._shared.tree_io decide --theme LIB   # a decision the judgment of the agent made
    echo '{"round": 2, "choices": {"1": "stated"}, "delegated": "LIB-J01"}' | python -m \\
        skills._shared.tree_io confirm --theme LIB   # the answers the judgment of the agent chose
    echo '{"answers": [...]}' | python -m skills._shared.tree_io changes --theme LIB \\
        --with-answers   # the same, as if those answers were written
    echo '{"text": "..."}' | python -m skills._shared.tree_io join --theme LIB \\
        # the answer to the subject said in one go, once the round is confirmed
    python -m skills._shared.tree_io report --theme LIB   # .insight/reports/LIB.md
    echo '{"gates": ["endings"], "until": {"kind": "rounds", "rounds": 2}}' | python -m \\
        skills._shared.tree_io delegate --theme LIB   # the judgments the analyst delegated
    python -m skills._shared.tree_io end-delegation --theme LIB   # the analyst takes them back
    echo '{"gate": "endings", "targets": ["LIB-H01"], "reason": {"problem": "...", \\
        "options": ["...", "..."], "deciding_criterion": "...", "cites": ["LIB-H01-E01"]}}' | \\
        python -m skills._shared.tree_io judge --theme LIB   # a judgment answered, with its reason

Exit 0: done. Exit 1: error (message on stderr). Exit 3 (answer, propose, confirm,
join, decide, judge and report only): nothing was written, and why is in the JSON on stdout: the
check found violations (answer, propose, confirm, join, decide, judge), or no report can be
trusted (report, its ``reasons``).
``answer --dry-run`` never writes: it exits 3 when the check found violations and
0 when it found none.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NamedTuple

from ruamel.yaml import YAMLError

from insight_blueprint.models.analysis_stage import SETTLED, AnalysisStage
from insight_blueprint.models.common import now_jst
from insight_blueprint.models.journal import HEARING, QUESTION
from insight_blueprint.models.tree import (
    NextCandidate,
    QuestionNode,
    QuestionTree,
    RootRevision,
    TreeDecision,
    TreeDecisionKind,
    design_id_of,
)
from insight_blueprint.validate import validate_tree_schema
from skills._shared._atomic import write_lock
from skills._shared._stdin import read_payload
from skills._shared.delegation_io import delegate, end_delegation, judge
from skills._shared.design_io import DEFAULT_BASE_DIR, resolve_base_dir
from skills._shared.design_journal import (
    append_journal_event,
    journal_events,
    stage_reading,
)
from skills._shared.strength_read import chat
from skills._shared.tree_check import (
    check_last_decision,
    reported,
)
from skills._shared.tree_delegation import require_decision_mark
from skills._shared.tree_read import (
    WalkState,
    handover,
    load_tree,
    load_tree_model,
    named_like_its_file,
    position,
    progress,
    render,
    render_design,
    require_design,
    tree_path,
)
from skills._shared.tree_report import ReportStop, report
from skills._shared.tree_round import answer, changes, check_draft
from skills._shared.tree_write import checked_tree, dump_model, save_checked, write_tree


def create_tree(
    *, theme_id: str, question: str, aim: dict, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Create the tree of a theme with its root question and first root revision."""
    with write_lock(base_dir):
        if tree_path(theme_id, base_dir).exists():
            raise ValueError(f"The question tree of theme '{theme_id}' already exists")
        revision = {
            "revision": 1,
            "question": question,
            "aim": aim,
            "created_at": now_jst(),
        }
        tree = {
            "theme_id": theme_id,
            "root_revisions": [revision],
            "nodes": [{"id": f"{theme_id}-Q01", "question": question}],
        }
        checked = named_like_its_file(validate_tree_schema(tree), theme_id)
        return dump_model(save_checked(checked, theme_id, base_dir))


def _next_node_id(tree: QuestionTree) -> str:
    prefix = f"{tree.theme_id}-Q"
    max_n = max(int(n.id[len(prefix) :]) for n in tree.nodes)
    return f"{prefix}{max_n + 1:02d}"


def _require_question_event(event_id: str, base_dir: Path) -> None:
    events = journal_events(design_id_of(event_id), base_dir)
    event = next((e for e in events if e.get("id") == event_id), None)
    if event is None:
        raise ValueError(f"journal event '{event_id}' not found")
    if event.get("type") != QUESTION:
        raise ValueError(
            f"journal event '{event_id}' is not a question (type: {event.get('type')})"
        )


def add_node(
    theme_id: str,
    *,
    question: str,
    parent_question_id: str | None,
    contribution: str = "",
    origin_event_id: str | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Add a node under *parent_question_id* and return it.

    With *origin_event_id* this promotes a journal ``question``: the event must
    exist and be a question.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        node_id = _next_node_id(tree)
        tree.nodes.append(
            QuestionNode.model_validate(
                {
                    "id": node_id,
                    "question": question,
                    "parent_question_id": parent_question_id,
                    "contribution": contribution,
                    "origin_event_id": origin_event_id,
                }
            )
        )
        # The shape is checked before the journal is read, so a malformed event id
        # never reaches a path.
        checked = checked_tree(tree, theme_id)
        if origin_event_id is not None:
            _require_question_event(origin_event_id, base_dir)
        return dump_model(save_checked(checked, theme_id, base_dir).node(node_id))


def link_design(
    theme_id: str, node_id: str, design_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Link a design of the same theme to a node and return the node. Idempotent."""
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        node = tree.node(node_id)
        design_theme = require_design(design_id, base_dir).get("theme_id")
        if design_theme != theme_id:
            raise ValueError(
                f"design '{design_id}' belongs to theme '{design_theme}', not '{theme_id}'"
            )
        if design_id not in node.design_ids:
            node.design_ids.append(design_id)
        return dump_model(write_tree(tree, theme_id, base_dir).node(node_id))


def link_derived_design(
    theme_id: str, design_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> dict:
    """Link a derived design to every node its parent is linked to. Idempotent.

    A derived design is another hypothesis for the question its parent answers,
    so nobody is asked for the node. ``node_ids`` is empty when the parent is
    on no node or the theme has no tree: nothing is written then.
    """
    with write_lock(base_dir):
        design = require_design(design_id, base_dir)
        parent_id = design.get("parent_id")
        if not parent_id:
            raise ValueError(f"design '{design_id}' has no parent_id")
        design_theme = design.get("theme_id")
        if design_theme != theme_id:
            raise ValueError(
                f"design '{design_id}' belongs to theme '{design_theme}', not '{theme_id}'"
            )
        result = {"design_id": design_id, "parent_id": parent_id, "node_ids": []}
        if not load_tree(theme_id, base_dir):
            return result
        tree = load_tree_model(theme_id, base_dir)
        shared = [n for n in tree.nodes if parent_id in n.design_ids]
        missing = [node for node in shared if design_id not in node.design_ids]
        for node in missing:
            node.design_ids.append(design_id)
        if missing:
            write_tree(tree, theme_id, base_dir)
        return {**result, "node_ids": [node.id for node in shared]}


def revise_root(
    theme_id: str,
    *,
    question: str | None = None,
    aim: dict | None = None,
    bump: bool,
    reason: str = "",
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Change the root question or the aim, and return the tree.

    *bump* appends a new root revision, which needs *reason*. Without it the
    current revision is reworded in place and answers keep their revision.
    """
    with write_lock(base_dir):
        # The payload is JSON a model wrote; "false" as a string would bump.
        if not isinstance(bump, bool):
            raise ValueError("bump must be true or false")
        if question is None and aim is None:
            raise ValueError("revise-root needs a new question or aim")
        if reason and not bump:
            raise ValueError(
                "a reason is kept only with a bump; without one it is lost"
            )
        tree = load_tree_model(theme_id, base_dir)
        current = tree.current_revision()
        revised = current.model_dump()
        if question is not None:
            revised["question"] = question
        if aim is not None:
            revised["aim"] = aim
        if bump:
            revised |= {
                "revision": current.revision + 1,
                "reason": reason,
                "created_at": now_jst(),
            }
            tree.root_revisions.append(RootRevision.model_validate(revised))
        else:
            tree.root_revisions[-1] = RootRevision.model_validate(revised)
        tree.root().question = tree.current_revision().question
        return dump_model(write_tree(tree, theme_id, base_dir))


def decide(
    theme_id: str,
    *,
    kind: str,
    node_id: str,
    reason: str,
    cites: Sequence[str] = (),
    with_node_ids: Sequence[str] = (),
    delegated: str | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Append a decision to the tree and return it, if its cites pass the check.

    *with_node_ids* names the questions handed over together with *node_id*
    (ADR-0061 1). They take no kind: the kind says how *node_id* stands to the
    questions the decision before named.

    The round is never passed: a ``start`` is taken at round 0, any other kind
    at the last reflection round, which is the one whose answers it was made on.

    *cites* names the journal events the reason rests on (ADR-0058). A decision
    that cites is checked before it is saved, and with any violation nothing is
    saved: the result is then ``{"violations": [...]}`` instead of the decision.
    A reason without cites is not checked.

    *delegated* is the id of the judgment of the gate ``next_question`` the
    dialogue agent answered for the analyst (ADR-0086 5). The decision then
    names it, and is written only if ``tree_delegation.require_decision_mark``
    passes it: ``tree_io judge`` wrote it for *node_id* and every question of
    *with_node_ids* under the scope in force, no decision names it yet (one
    judgment gives one decision), and the kind is not ``close`` (ADR-0085 5).
    """
    with write_lock(base_dir):
        is_start = TreeDecisionKind(kind) is TreeDecisionKind.start
        tree = load_tree_model(theme_id, base_dir)
        if delegated is not None:
            require_decision_mark(
                tree,
                delegated,
                TreeDecisionKind(kind),
                node_id,
                with_node_ids or (),
                base_dir,
            )
        tree.decisions.append(
            TreeDecision.model_validate(
                {
                    "round": 0 if is_start else tree.current_round(),
                    "kind": kind,
                    "node_id": node_id,
                    "with_node_ids": with_node_ids,
                    "reason": reason,
                    "cites": cites,
                    "delegated": delegated,
                    "created_at": now_jst(),
                }
            )
        )
        # Checked before the journals are read, so a malformed cite never reaches a path.
        candidate_tree = checked_tree(tree, theme_id)
        violations = [
            reported(v) for v in check_last_decision(candidate_tree, base_dir)
        ]
        if violations:
            return {"violations": violations}
        return dump_model(
            save_checked(candidate_tree, theme_id, base_dir).decisions[-1]
        )


def candidates(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> list[dict]:
    """The next candidates: untouched nodes, each with its notes when it has any."""
    return [
        {
            "id": node.id,
            "question": node.question,
            "parent_question_id": node.parent_question_id,
            "contribution": node.contribution,
            **(
                {"next_candidate": dump_model(node.next_candidate)}
                if node.next_candidate is not None
                else {}
            ),
        }
        for node in load_tree_model(theme_id, base_dir).untouched_nodes()
    ]


def candidate(
    theme_id: str,
    node_id: str,
    *,
    ask: str = "",
    changes_if: str = "",
    known: str = "",
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Replace the notes of a node and return it; a recorded answer is kept.

    The answer answers the old question, so *ask* cannot change while one is
    recorded.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        node = tree.node(node_id)
        note = node.next_candidate
        recorded = note if note is not None and note.answer else None
        if recorded is not None and ask != recorded.ask:
            raise ValueError(
                f"{node_id} already has an answer to its ask; the ask cannot change"
            )
        node.next_candidate = NextCandidate.model_validate(
            (recorded.model_dump() if recorded is not None else {})
            | {"ask": ask, "changes_if": changes_if, "known": known}
        )
        return dump_model(write_tree(tree, theme_id, base_dir).node(node_id))


def hear(
    theme_id: str,
    node_id: str,
    *,
    answer: str,
    answered_by: str,
    answered_at: str,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Record the answer a person gave to the ask of a node and return the node.

    Recording again replaces the answer.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        node = tree.node(node_id)
        note = node.next_candidate
        if note is None or not note.ask:
            raise ValueError(f"{node_id} has no ask to answer")
        node.next_candidate = NextCandidate.model_validate(
            note.model_dump()
            | {"answer": answer, "answered_by": answered_by, "answered_at": answered_at}
        )
        return dump_model(write_tree(tree, theme_id, base_dir).node(node_id))


def copy_hearing(
    theme_id: str,
    node_id: str,
    design_id: str,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict:
    """Copy the recorded answer of a node into the journal of *design_id*.

    The text goes in verbatim, by code, so a model never retypes it. It is
    written once: the same answer already in the journal is not written again.
    A design in a terminal status is refused: nothing is added to its journal.
    """
    with write_lock(base_dir):
        node = load_tree_model(theme_id, base_dir).node(node_id)
        if design_id not in node.design_ids:
            raise ValueError(f"design '{design_id}' is not linked to {node_id}")
        note = node.next_candidate
        if note is None or not note.answer:
            return {"copied": False, "reason": f"{node_id} has no answer to copy"}

        assert note.answered_at is not None  # the model requires it with an answer
        metadata = {
            "node_id": node_id,
            "ask": note.ask,
            "answered_by": note.answered_by,
            "answered_at": note.answered_at.isoformat(),
        }
        same = {k: metadata[k] for k in ("node_id", "answered_by", "answered_at")}
        for existing in journal_events(design_id, base_dir):
            old = existing.get("metadata")
            old = old if isinstance(old, dict) else {}
            # YAML reads an unquoted date back as a date, not the string we wrote.
            if (
                existing.get("type") == HEARING
                and existing.get("content") == note.answer
                and {k: str(old.get(k)) for k in same} == same
            ):
                return {
                    "copied": False,
                    "reason": "the answer is already in the journal",
                }

        design = require_design(design_id, base_dir)
        # A finished analysis keeps the record it ended on, and a stopped one
        # is not resumed (ADR-0064 7).
        reading = stage_reading(design_id, base_dir, design)
        if reading.stage in SETTLED:
            # A finished design is named by its status, as the analyst knows it.
            ended = reading.stage is AnalysisStage.finished
            said = reading.status if ended else reading.stage
            raise ValueError(
                f"{design_id} is {said.value}: it takes no new hearing. "
                f"The answer stays on {node_id}; copy it into the next design linked there"
            )

        event = append_journal_event(
            design_id,
            {"type": HEARING, "content": note.answer, "metadata": metadata},
            base_dir,
        )
        return {"copied": True, "event": event}


def _required(args: argparse.Namespace, name: str) -> str:
    value = getattr(args, name)
    if value is None:
        raise ValueError(f"--{name} is required for {args.command}")
    return value


def _say_where_it_looked(theme_id: str, base_dir: Path) -> None:
    # "No tree" also comes back when the caller stands in another directory,
    # so say which file was looked for.
    looked = tree_path(theme_id, base_dir).resolve()
    print(f"tree_io: no tree at {looked}", file=sys.stderr)


def _get(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    tree = load_tree(args.theme, base_dir=base)
    if not tree:
        _say_where_it_looked(args.theme, base)
    return tree


def _position(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    where = position(args.theme, base_dir=base)
    if where["state"] is WalkState.no_tree:
        _say_where_it_looked(args.theme, base)
    return where


def _report(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    result = report(args.theme, base_dir=base)
    if not result["written"] and result["reasons"][0]["kind"] is ReportStop.no_tree:
        _say_where_it_looked(args.theme, base)
    return result


def _changes(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    if not args.with_answers:
        return changes(args.theme, base_dir=base)
    # Stdin is read only on request: a pipe that never closes would block (see read_payload).
    given = read_payload()
    if not isinstance(given, dict):
        raise ValueError('--with-answers needs {"answers": [...]} on stdin')
    others = sorted(set(given) - {"answers"})
    if others:
        raise ValueError(
            f"--with-answers takes only answers on stdin, not {', '.join(others)}"
        )
    # Without them the command would give what the tree holds, and pass for more.
    if given.get("answers") is None:
        raise ValueError('--with-answers needs {"answers": [...]} on stdin')
    return changes(args.theme, answers=given["answers"], base_dir=base)


def _chat(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    if not args.with_reply:
        return chat(args.theme, base_dir=base)
    # Stdin is read only on request, as for changes --with-answers.
    given = read_payload()
    if not isinstance(given, dict):
        raise ValueError('--with-reply needs {"round": N, "choices": {...}} on stdin')
    return chat(args.theme, reply=given, base_dir=base)


def _render(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    if (args.theme is None) == (args.design is None):
        raise ValueError("render takes exactly one of --theme and --design")
    if args.design is not None:
        if args.upload:
            raise ValueError("--upload goes with render --theme only")
        return render_design(args.design, base_dir=base)
    return render(args.theme, upload=args.upload, base_dir=base)


# proposal_io imports this module, so its commands import it only when they run.
def _propose(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    from skills._shared.proposal_io import propose

    return propose(args.theme, base_dir=base, **payload)


def _confirm(args: argparse.Namespace, base: Path, payload: dict) -> Any:
    from skills._shared.proposal_io import confirm

    return confirm(args.theme, dry_run=args.dry_run, base_dir=base, **payload)


def _join(args: argparse.Namespace, base: Path, payload: dict) -> dict[str, Any]:
    from skills._shared.proposal_io import join

    return join(args.theme, base_dir=base, **payload)


_Handler = Callable[[argparse.Namespace, Path, dict], Any]


# The flags a command may refuse, in the order they are checked: with two wrong,
# the first is named. The value is what the refusal says after the commands.
_FLAGS: dict[str, str] = {
    "with_answers": "",
    "upload": "",
    "with_reply": "",
    "dry_run": ": no other command checks without writing",
}


class _Command(NamedTuple):
    handler: _Handler
    # Whether the command reads a JSON payload from stdin.
    takes_payload: bool
    # The flags of _FLAGS the command takes; any other is refused before it runs.
    flags: frozenset[str] = frozenset()


_COMMANDS: dict[str, _Command] = {
    "create": _Command(lambda a, base, p: create_tree(base_dir=base, **p), True),
    "add-node": _Command(
        lambda a, base, p: add_node(a.theme, base_dir=base, **p), True
    ),
    "link": _Command(
        lambda a, base, p: link_design(
            a.theme, _required(a, "node"), _required(a, "design"), base_dir=base
        ),
        False,
    ),
    "link-derived": _Command(
        lambda a, base, p: link_derived_design(
            a.theme, _required(a, "design"), base_dir=base
        ),
        False,
    ),
    "decide": _Command(lambda a, base, p: decide(a.theme, base_dir=base, **p), True),
    "delegate": _Command(
        lambda a, base, p: delegate(a.theme, base_dir=base, **p), True
    ),
    "judge": _Command(lambda a, base, p: judge(a.theme, base_dir=base, **p), True),
    "end-delegation": _Command(
        lambda a, base, p: end_delegation(a.theme, base_dir=base),
        False,
    ),
    "candidates": _Command(
        lambda a, base, p: candidates(a.theme, base_dir=base), False
    ),
    "candidate": _Command(
        lambda a, base, p: candidate(a.theme, _required(a, "node"), base_dir=base, **p),
        True,
    ),
    "hear": _Command(
        lambda a, base, p: hear(a.theme, _required(a, "node"), base_dir=base, **p),
        True,
    ),
    "copy-hearing": _Command(
        lambda a, base, p: copy_hearing(
            a.theme, _required(a, "node"), _required(a, "design"), base_dir=base
        ),
        False,
    ),
    "revise-root": _Command(
        lambda a, base, p: revise_root(a.theme, base_dir=base, **p), True
    ),
    "answer": _Command(
        lambda a, base, p: (check_draft if a.dry_run else answer)(
            a.theme, base_dir=base, **p
        ),
        True,
        frozenset({"dry_run"}),
    ),
    "propose": _Command(_propose, True),
    "confirm": _Command(_confirm, True, frozenset({"dry_run"})),
    "join": _Command(_join, True),
    "get": _Command(_get, False),
    "position": _Command(_position, False),
    "handover": _Command(lambda a, base, p: handover(a.theme, base_dir=base), False),
    "progress": _Command(lambda a, base, p: progress(a.theme, base_dir=base), False),
    "changes": _Command(_changes, False, frozenset({"with_answers"})),
    "render": _Command(_render, False, frozenset({"upload"})),
    "chat": _Command(_chat, False, frozenset({"with_reply"})),
    "report": _Command(_report, False),
}

# 3, not 1: 1 stays "the call or a file is wrong", and a caller must
# tell that apart from "rewrite the answer" or "fix what the reason names".
_NOTHING_WRITTEN: dict[str, Callable[[dict], bool]] = {
    "answer": lambda result: bool(result["violations"]),
    "propose": lambda result: bool(result["violations"]),
    "confirm": lambda result: bool(result["violations"]),
    "join": lambda result: not result["written"],
    "decide": lambda result: "violations" in result,
    "judge": lambda result: "violations" in result,
    "report": lambda result: not result["written"],
}


def _refuse_flags_of_other_commands(
    args: argparse.Namespace, flags: frozenset[str]
) -> None:
    for flag, why in _FLAGS.items():
        if getattr(args, flag) and flag not in flags:
            takers = " and ".join(n for n, c in _COMMANDS.items() if flag in c.flags)
            option = "--" + flag.replace("_", "-")
            raise ValueError(f"{option} goes with {takers} only{why}")


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tree_io")
    parser.add_argument("command", choices=list(_COMMANDS))
    parser.add_argument("--base-dir", default=str(DEFAULT_BASE_DIR))
    parser.add_argument("--theme", default=None)
    parser.add_argument("--node", default=None)
    parser.add_argument("--design", default=None)
    parser.add_argument("--with-answers", action="store_true")
    parser.add_argument("--with-reply", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args(argv)
    base = resolve_base_dir(Path(args.base_dir))
    handler, takes_payload, flags = _COMMANDS[args.command]

    try:
        _refuse_flags_of_other_commands(args, flags)
        payload = read_payload() if takes_payload else {}
        if args.command not in ("create", "render") and args.theme is None:
            raise ValueError(f"--theme is required for {args.command}")
        result = handler(args, base, payload)
    # A payload or a file that cannot be read is the caller's to fix, not a crash.
    except (ValueError, TypeError, YAMLError, OSError) as exc:
        print(f"tree_io: {exc}", file=sys.stderr)
        return 1

    json.dump(result, sys.stdout, ensure_ascii=False, default=str)
    refused = _NOTHING_WRITTEN.get(args.command)
    return 3 if refused is not None and refused(result) else 0


if __name__ == "__main__":
    raise SystemExit(_main())
