"""Reads of the question tree of a theme (Epic 18, ADR-0024).

Reads of the canonical file ``.insight/themes/{theme_id}_tree.yaml`` and of
the designs and journals it links to. Nothing here writes the canonical file:
``progress`` and ``position`` derive from the status of the linked designs, and
``render`` writes only the generated view ``{theme_id}_tree.html`` next to it. The page
is built by ``tree_render`` and is never edited.

The final report ``reports/{theme_id}.md`` is written by ``tree_report``.

Writes go through ``tree_io`` and ``tree_round``, which save through ``tree_write``.
``tree_io`` also carries the CLI for these reads.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from datetime import datetime
from enum import StrEnum
from html import unescape as unescape_html
from pathlib import Path
from typing import Any, cast

from pydantic import BaseModel

from insight_blueprint.models.analysis_stage import (
    OFF_THE_WALK,
    AnalysisStage,
)
from insight_blueprint.models.delegation import DelegatedGate
from insight_blueprint.models.design import AnalysisDesign, DesignStatus
from insight_blueprint.models.journal import delegated_of
from insight_blueprint.models.precheck import FieldChange
from insight_blueprint.models.proposal import RoundProposal
from insight_blueprint.models.tree import (
    Answer,
    Progress,
    QuestionTree,
    Strength,
    TreeDecisionKind,
    design_id_of,
)
from skills._shared._atomic import atomic_write_text
from skills._shared.delegated_words import JudgmentRow
from skills._shared.design_check import check_reading
from skills._shared.design_files import theme_of
from skills._shared.design_io import (
    DEFAULT_BASE_DIR,
    designs_of_theme,
    load_design,
)
from skills._shared.design_journal import journal_events, stage_reading
from skills._shared.design_note import DesignNote, note_anchor, render_note
from skills._shared.design_note_read import load_design_note, render_design_note
from skills._shared.design_precheck import precheck_reading
from skills._shared.handover import (
    AskWhy,
    HandoverDesign,
    differing_rows,
    to_hand_over,
)
from skills._shared.handover_words import (
    HANDOVER_ROW_WORDS,
)
from skills._shared.precheck_words import (
    change_label,
    change_texts,
    not_probed_text,
)
from skills._shared.scan import scan_sent
from skills._shared.strength_screen import (
    confirmed_of,
    screen_of,
)
from skills._shared.tree_changes import (
    AnalysedSince,
    analysed_since,
    answer_changes,
    cited_above,
    statement_change,
    uncited_below,
)
from skills._shared.tree_check import (
    CitedEvent,
    Violation,
    check_cited,
    designs_without_verdict,
)
from skills._shared.tree_delegation import delegation_reading, load_delegation
from skills._shared.tree_files import (
    load_tree as load_tree,
)
from skills._shared.tree_files import (
    load_tree_model as load_tree_model,
)
from skills._shared.tree_files import (
    named_like_its_file as named_like_its_file,
)
from skills._shared.tree_files import (
    tree_path as tree_path,
)
from skills._shared.tree_proposal import load_proposal
from skills._shared.tree_render import (
    CheckFailed,
    DesignSummary,
    render_tree_html,
)
from skills._shared.tree_words import (
    judgment_rows,
)


def require_design(design_id: str, base_dir: Path) -> dict:
    """The design *design_id*; ValueError if it does not exist."""
    design = load_design(design_id, base_dir)
    if not design:
        raise ValueError(f"design '{design_id}' not found")
    return design


def status_of(design: dict) -> DesignStatus:
    return DesignStatus(design["status"])


def _designs_and_stages(
    design_ids: Iterable[str], base_dir: Path
) -> tuple[dict[str, dict], dict[str, AnalysisStage]]:
    """Each design of *design_ids* and its analysis stage, each read once, in order.

    One design at a time, so the first broken design is the one reported.
    """
    designs: dict[str, dict] = {}
    stages: dict[str, AnalysisStage] = {}
    for design_id in dict.fromkeys(design_ids):
        designs[design_id] = require_design(design_id, base_dir)
        stages[design_id] = stage_reading(design_id, base_dir, designs[design_id]).stage
    return designs, stages


def _with_stages(
    design_ids: Iterable[str], stages: Mapping[str, AnalysisStage]
) -> list[dict[str, str]]:
    """*design_ids* with the stage of each, as ``position`` and ``progress`` return them."""
    return [{"design_id": d, "stage": stages[d].value} for d in design_ids]


def progress(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict[str, dict]:
    """The progress of every node, folded from the stages of its linked designs.

    Each node gets ``progress``, its word or ``None``; ``below``, how many
    nodes under it have each word (furthest first, words with none left out);
    and ``designs``, each design linked to the node itself with its stage.
    The rule is ``QuestionTree.progress``, the one the page shows (ADR-0057,
    ADR-0061 7).
    """
    tree = load_tree_model(theme_id, base_dir)
    _, stages = _designs_and_stages(
        (d for node in tree.nodes for d in node.design_ids), base_dir
    )
    words = tree.progress(stages)
    below = tree.progress_below(words)
    return {
        node.id: {
            "progress": None if node.id not in words else words[node.id].value,
            "designs": _with_stages(node.design_ids, stages),
            "below": {
                p.value: below[node.id][p]
                for p in reversed(Progress)
                if below[node.id][p]
            },
        }
        for node in tree.nodes
    }


def changes_of(tree: QuestionTree) -> dict[str, Any]:
    """The values of ``tree_io changes`` for *tree*, which need not be the one on disk.

    The page ``render`` writes shows the same values with the content of each
    event; here a skill gets them to show the analyst (ADR-0056).
    """
    return {
        "answer_changes": [
            _as_json(change) for change in answer_changes(tree).values()
        ],
        "cited_above": _by_node(cited_above(tree)),
        "uncited_below": _by_node(uncited_below(tree)),
    }


def analysed_since_of(tree: QuestionTree, base_dir: Path) -> tuple[AnalysedSince, ...]:
    """The undetermined statements of the subject whose question is analysed now.

    Read with the journals and the stages of the designs, so the same answer
    comes back raised once the analysis it waited for is done (US-7 AC 3).
    """
    current = tree.root().current_answer()
    if current is None:
        return ()
    events, _ = cited_events(
        (cite for statement in current.statements for cite in statement.cites),
        base_dir,
    )
    _, stages = _designs_and_stages(
        (d for node in tree.nodes for d in node.design_ids), base_dir
    )
    analysed = {
        node_id
        for node_id, word in tree.progress(stages).items()
        if word is Progress.analyzed
    }
    questions = {
        event_id: event.content
        for event_id, event in events.items()
        if event.type == "question"
    }
    return analysed_since(tree, questions, analysed)


def analysed_since_as_json(tree: QuestionTree, base_dir: Path) -> list[dict[str, Any]]:
    """``analysed_since_of`` as ``tree_io changes`` prints it."""
    return [_as_json(found) for found in analysed_since_of(tree, base_dir)]


def statement_changes_of(
    tree: QuestionTree, node_ids: Sequence[str]
) -> list[dict[str, Any]]:
    """What the last answer of each of *node_ids* changed, statement by statement.

    *tree* need not be the one on disk: ``tree_io answer --dry-run`` passes the
    tree it would save, and shows the analyst nothing else (ADR-0075).
    """
    return [_as_json(statement_change(tree.node(node_id))) for node_id in node_ids]


def _as_json(entry: BaseModel) -> dict[str, Any]:
    return cast(dict[str, Any], _view_where_marked(entry.model_dump(mode="json")))


_UNMARKED = (("analyst_view", False), ("strength", None), ("delegated", None))


def _view_where_marked(value: object) -> object:
    """*value* with the marks of a statement left out where it holds none.

    A statement is shown as the tree file holds it: ``analyst_view`` only
    where marked, ``strength`` only where chosen, ``delegated`` only where a
    judgment wrote it. Every other field stays, default or not.
    """
    if isinstance(value, list):
        return [_view_where_marked(item) for item in value]
    if not isinstance(value, dict):
        return value
    return {
        key: _view_where_marked(item)
        for key, item in value.items()
        if (key, item) not in _UNMARKED
    }


def _by_node(
    found: Mapping[str, tuple[BaseModel, ...]],
) -> dict[str, list[dict[str, Any]]]:
    """The entries of each node as JSON, keyed by the id of that node."""
    return {
        node_id: [_as_json(entry) for entry in entries]
        for node_id, entries in found.items()
    }


class WalkState(StrEnum):
    """Where the walk of a theme stands. Derived by ``position``, never stored."""

    no_tree = "no_tree"
    no_decision = "no_decision"
    not_started = "not_started"
    in_progress = "in_progress"
    concluded = "concluded"
    closed = "closed"


def _made_after(design_id: str, design: dict, decision_time: datetime | None) -> bool:
    """Whether the design was created after the decision.

    A decision without a time (a tree written by hand) counts every design as
    later: the caller then reaches the theme reflection, where the analyst is
    asked, instead of designing the node a second time unasked.
    """
    if decision_time is None:
        return True
    raw = design.get("created_at")
    try:
        return datetime.fromisoformat(str(raw)) > decision_time
    except (TypeError, ValueError):
        # Guessing here would pin the walk to one state run after run.
        raise ValueError(
            f"design '{design_id}': created_at {raw!r} cannot be compared with "
            f"the decision of {decision_time.isoformat()}"
        ) from None


def _before_the_screen(
    theme_id: str,
    decisions: int,
    unfinished: list[str],
    no_analysis_yet: list[str],
    made_since: list[str],
    designs: Mapping[str, dict],
    stages: Mapping[str, AnalysisStage],
    base_dir: Path,
) -> tuple[list[str], bool]:
    """The analyses asked one by one before the strength screen, and whether it is shown now.

    The screen is shown once every analysis the decision names has run, and
    either one waits for its reflection or the proposal of this decision is
    not confirmed yet; a round whose analyses were all stopped has no result
    to write, and shows none (ADR-0078 9, 10). It waits while one is asked first.
    """
    waiting = [d for d in unfinished if stages[d] is AnalysisStage.awaiting_reflection]
    ask_first = [d for d in waiting if _asked_first(d, designs[d], base_dir)]
    if ask_first or no_analysis_yet or len(waiting) < len(unfinished):
        return ask_first, False
    if waiting:
        return [], True
    if all(stages[d] is AnalysisStage.stopped for d in made_since):
        return [], False
    proposal = load_proposal(theme_id, base_dir)
    confirmed = proposal is not None and proposal.confirmed_for(decisions)
    return [], not confirmed


def _asked_first(design_id: str, design: dict, base_dir: Path) -> bool:
    """Whether the ending of *design_id* is asked before the screen (ADR-0078 9).

    A design that judges a hypothesis ends on a verdict, and a difference the
    check of the computation found is the analyst's to answer.
    """
    if AnalysisDesign.model_validate(design).form().judges:
        return True
    check = check_reading(design_id, base_dir).check
    return check is not None and bool(check.differences())


def position(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict:
    """Where the walk of the theme stands, derived from the last decision. Writes nothing.

    The walk reads every node the last decision names: its ``node_id`` and the
    nodes handed over with it (ADR-0061 5). An analysis is unfinished until it
    is finished or stopped; a stopped one is never resumed, so it does not hold
    the walk. Nor does one whose result is not used yet, though it is not over
    (ADR-0080 5). ``state`` is a ``WalkState``:

    - ``no_tree`` / ``no_decision``: nothing names a node yet.
    - ``in_progress``: ``design_ids`` are the unfinished designs on the nodes.
      After a ``close`` only designs made since the close count: what the
      analyst left unfinished when closing stays closed.
    - ``concluded``: ``design_ids`` were made after the decision, every node
      has one of them, and none is unfinished; the round still lacks its
      decision, and its theme reflection while ``screen`` is true.
    - ``not_started``: none is unfinished, and ``undesigned_node_ids`` names
      the nodes with no design made on them since the decision. A finished
      analysis on another node waits: the round is reflected on as one.
    - ``closed``: the last decision closed the walk at ``node_id``, and no
      design was made on it since. ``closed_with_node_ids`` are the other
      nodes the walk held, which stopped with it.

    Beside the state: ``node_id`` and ``decision``, the last decision;
    ``node_ids``, every node it names, its own first; ``undesigned_node_ids``,
    those with no design made since the decision (none after a ``close``);
    ``closed_with_node_ids``, the nodes a ``close`` stopped beside its own
    (none for another decision);
    ``nodes``, for each of
    them in that order, every design linked there with its analysis stage;
    ``ask_first``, the analyses asked how they end before the strength screen,
    and ``screen``, whether the screen is shown now (ADR-0078 9, 10);
    ``delegation``, the judgments the analyst delegated that are in force now,
    read from the delegation record and from nothing else (ADR-0085 3).
    """
    if not load_tree(theme_id, base_dir):
        return {"state": WalkState.no_tree}
    tree = load_tree_model(theme_id, base_dir)
    if not tree.decisions:
        return {"state": WalkState.no_decision}
    decision = tree.decisions[-1]
    closed = decision.kind is TreeDecisionKind.close
    named = [tree.node(node_id) for node_id in decision.node_ids()]
    linked = tree.designs_named_by(decision)
    designs, stages = _designs_and_stages(linked, base_dir)

    def later(design_ids: list[str]) -> list[str]:
        return [
            d for d in design_ids if _made_after(d, designs[d], decision.created_at)
        ]

    unfinished = [d for d in linked if stages[d] not in OFF_THE_WALK]
    if closed:
        unfinished = later(unfinished)
    # A node handed over is not dropped for want of a design: the walk waits for
    # one on it. A close names where the walk stopped, so it waits for none.
    undesigned = [] if closed else [n.id for n in named if not later(n.design_ids)]
    # A node that holds an analysis made before the decision is undesigned, yet the
    # walk carries that analysis to its end first: only a node with nothing at work
    # waits for a design before the screen.
    no_analysis_yet = [
        n.id
        for n in named
        if n.id in undesigned and not set(n.design_ids) & set(unfinished)
    ]
    ask_first, screen = _before_the_screen(
        theme_id, len(tree.decisions), unfinished, no_analysis_yet, later(linked),
        designs, stages, base_dir,
    )  # fmt: skip
    if unfinished:
        state, design_ids = WalkState.in_progress, unfinished
    elif undesigned:
        state, design_ids = WalkState.not_started, []
    elif made_since := later(linked):
        state, design_ids = WalkState.concluded, made_since
    else:
        state = WalkState.closed if closed else WalkState.not_started
        design_ids = []
    return {
        "state": state,
        "node_id": decision.node_id,
        "node_ids": decision.node_ids(),
        "decision": decision.model_dump(mode="json"),
        "design_ids": design_ids,
        "undesigned_node_ids": undesigned,
        "closed_with_node_ids": tree.closed_with(decision),
        "ask_first": ask_first,
        "screen": screen,
        "delegation": delegation_reading(tree, base_dir),
        "nodes": [
            {"node_id": node.id, "designs": _with_stages(node.design_ids, stages)}
            for node in named
        ],
    }


def cited_journal_events(cited: set[str], base_dir: Path) -> Iterator[dict]:
    """The journal events whose id is in *cited*.

    An event counts only in the journal its id names: the same id written into
    another design's journal must not back a cite. An id that appears twice is
    yielded twice; the caller decides what that means.
    """
    for design_id in sorted({design_id_of(cite) for cite in cited}):
        for event in journal_events(design_id, base_dir):
            event_id = event.get("id")
            if (
                isinstance(event_id, str)
                and event_id in cited
                and design_id_of(event_id) == design_id
            ):
                yield event


def cited_events(
    cited: Iterable[str], base_dir: Path
) -> tuple[dict[str, CitedEvent], list[str]]:
    """Each event whose id is in *cited*, and the ids two events share, in the order found.

    A shared id keeps its first event: tree_check refuses to check on it, but
    render must still show a page.
    """
    events: dict[str, CitedEvent] = {}
    duplicated: list[str] = []
    for event in cited_journal_events(set(cited), base_dir):
        event_id = event["id"]
        if event_id in events:
            duplicated.append(event_id)
            continue
        metadata = event.get("metadata")
        direction = metadata.get("direction") if isinstance(metadata, dict) else None
        content = event.get("content")
        events[event_id] = CitedEvent(
            id=event_id,
            type=str(event.get("type") or ""),
            direction=None if direction is None else str(direction),
            # A hand-written "content: 34.6" loads as a float, not as text.
            content="" if content is None else str(content),
            delegated=delegated_of(event),
        )
    return events, duplicated


def design_notes_of(theme_id: str, base_dir: Path) -> dict[str, DesignNote]:
    """The note of every design of the theme, keyed by the id of its file name.

    One design that cannot be built stops the whole page.
    """
    return {
        design_id: note_of(design_id, base_dir)
        for design_id in designs_of_theme(theme_id, base_dir)
    }


def note_of(design_id: str, base_dir: Path) -> DesignNote:
    """The note of *design_id*; an error names the design whose note failed."""
    try:
        return load_design_note(design_id, base_dir)
    except ValueError as exc:
        reason = " ".join(str(exc).split())
        raise ValueError(
            f"analysis note of '{design_id}' cannot be built: {reason}"
        ) from exc


def require_linked_designs_exist(tree: QuestionTree, designs: Iterable[str]) -> None:
    """Progress is derived from linked designs, so each must exist."""
    known = set(designs)
    for node in tree.nodes:
        for design_id in node.design_ids:
            if design_id not in known:
                raise ValueError(f"design '{design_id}' not found")


def delegated_stated(answer: Answer | None) -> list[dict[str, str]]:
    """Each sentence of *answer* said as stated by a delegated judgment (ADR-0087 4).

    The gate before sending lists them first (``/report-export``,
    ``/tree-upload``), so the code names them and no step counts them.
    """
    if answer is None:
        return []
    return [
        {"text": s.text, "delegated": s.delegated}
        for s in answer.statements
        if s.strength is Strength.stated and s.delegated
    ]


def tree_marks(tree: QuestionTree) -> Iterator[str]:
    """The judgment id of every mark the tree holds: statements of every round, then decisions."""
    for _, judgment_id, _ in tree.marks():
        yield judgment_id


def theme_judgments(
    tree: QuestionTree, notes: Iterable[DesignNote], base_dir: Path
) -> tuple[JudgmentRow, ...]:
    """Every judgment of the theme's delegation record, then each mark it does not hold.

    A judgment no record marks (a check before a hand-over) is listed too. A
    theme that never delegated and holds no mark gives none, so its pages are
    as they were. A record that does not read stops the reader, as it stops
    ``tree_check --theme``.
    """
    record = load_delegation(tree.theme_id, base_dir)
    marked = [
        *tree_marks(tree),
        *(e.delegated for note in notes for e in note.events if e.delegated),
    ]
    held = [] if record is None else [j.id for j in record.judgments()]
    set_aside = {
        (e.delegated, note.design.id)
        for note in notes
        for e in note.events
        if e.delegated and e.set_aside
    }
    return judgment_rows(record, [*held, *marked], set_aside=set_aside)


def render(
    theme_id: str, base_dir: Path = DEFAULT_BASE_DIR, *, upload: bool = False
) -> dict[str, Any]:
    """Write ``{theme_id}_tree.html`` from the canonical tree and return its path.

    With *upload*, write ``{theme_id}_tree_upload.html`` instead: the page
    ``/tree-upload`` sends, with nothing said to the customer or asked by them
    (ADR-0081 7). The page of this machine is left as it is.

    The HTML is generated, never edited: the same tree, designs and journals give
    the same bytes. ``delegated_stated`` names each sentence of the subject a
    delegated judgment said as stated (``delegated_stated``). A linked design
    that no longer exists is an error (as in
    ``progress``) and nothing is written. Once the page is written, the
    standalone page ``notes/{id}.html`` of each design it holds is removed.

    A stale answer is not stored as withdrawn, so the page is where it shows. A
    cited id of an answer that two events share stops the check, not the page:
    it says so on the page. A decision that cites such an id shows neither
    event and stops nothing. A journal that cannot be read stops ``render``, so the analyst is
    told which file to fix.
    """
    tree = load_tree_model(theme_id, base_dir)
    design_notes = design_notes_of(theme_id, base_dir)
    require_linked_designs_exist(tree, design_notes)
    designs = {
        design_id: DesignSummary.of(note) for design_id, note in design_notes.items()
    }
    proposal = load_proposal(theme_id, base_dir)
    # Every round is read, since the page shows the history of each answer, and
    # so is every decision, since the page shows what each reason rests on. The
    # proposal of the round is read too: the strength screen shows what it cites.
    events, duplicated = cited_events(
        (
            *(
                cite
                for node in tree.nodes
                for answer in node.answers
                for statement in answer.statements
                for cite in statement.cites
            ),
            *(cite for decision in tree.decisions for cite in decision.cites),
            *proposal_cites(proposal),
        ),
        base_dir,
    )
    checked: list[Violation] | CheckFailed
    try:
        checked = check_cited(tree, events, duplicated, base_dir)
    except ValueError as exc:
        checked = CheckFailed(str(exc))
    html = render_tree_html(
        tree,
        designs,
        events,
        checked,
        {d: render_note(n) for d, n in design_notes.items()},
        shared=frozenset(duplicated),
        handover=_handover_designs(tree, design_notes, base_dir),
        strength=screen_of(
            tree,
            proposal,
            design_notes,
            events,
            designs_without_verdict(proposal.design_ids(), base_dir)
            if proposal
            else frozenset(),
            analysed_by_text(tree, base_dir) if proposal else {},
        ),
        confirmed=confirmed_of(tree, proposal),
        upload=upload,
        judgments=theme_judgments(tree, design_notes.values(), base_dir),
    )
    page = tree_path(theme_id, base_dir)
    path = (
        page.with_name(f"{page.stem}_upload.html")
        if upload
        else page.with_suffix(".html")
    )
    atomic_write_text(path, html)
    # A standalone page left from before the theme had a tree would be a
    # second, older reading surface. Removed only once the tree page is written.
    for design_id in design_notes:
        (Path(base_dir) / "notes" / f"{design_id}.html").unlink(missing_ok=True)
    stated = {"delegated_stated": delegated_stated(tree.root().current_answer())}
    if not upload:
        return {"path": str(path), **stated}
    # The gate before sending lists what the page holds (Epic 41 US-4 AC 1).
    metrics = {
        design_id: note.verdict.metrics if note.verdict else ()
        for design_id, note in design_notes.items()
    }
    scanned = scan_sent(html, path, base_dir, metrics, unescape=unescape_html)
    return {"path": str(path), **stated, "scan": scanned}


def analysed_by_text(tree: QuestionTree, base_dir: Path) -> dict[str, tuple[str, ...]]:
    """``analysed_since_of`` by the text of each statement, as the screen names them."""
    return {
        found.statement.text: found.node_ids
        for found in analysed_since_of(tree, base_dir)
    }


def proposal_cites(proposal: RoundProposal | None) -> Iterator[str]:
    """Every event a statement of *proposal* cites."""
    if proposal is None:
        return
    for draft in proposal.answers:
        for statement in draft.statements:
            yield from statement.cites
    for sentence in proposal.sentences:
        for variant in sentence.variants:
            for statement in variant.statements:
                yield from statement.cites
    yield from proposal.left_out


def _handover_designs(
    tree: QuestionTree, notes: Mapping[str, DesignNote], base_dir: Path
) -> list[HandoverDesign]:
    """The designs the check before a hand-over lays out: the page and the command read these.

    Each with the reading of its precheck (Epic 40) and with why the analyst
    is asked about it whatever is delegated, read once here so the page and
    ``handover`` show the same records.
    """
    chosen = to_hand_over(tree, {d: note.stage for d, note in notes.items()})
    record = load_delegation(tree.theme_id, base_dir)
    left = [d for d in chosen if record is not None and record.left_for_analyst(d)]
    gates = delegation_reading(tree, base_dir)["gates"]
    return [
        HandoverDesign.of(notes[d].design, precheck_reading(d, base_dir)).asked(
            left, DelegatedGate.scope_fix in gates
        )
        for d in chosen
    ]


def _change_json(change: FieldChange) -> dict[str, str]:
    # Joined as the judgment rows join them: the chat says a fix on one line.
    before, after = change_texts(change)
    return {
        "field": change.field,
        "label": change_label(change.field),
        "before": "／".join(before),
        "after": "／".join(after),
    }


def handover(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict[str, Any]:
    """The check before a hand-over, as the page lays it out. Writes nothing.

    ``design_ids`` are the designs to read before they are handed over, in the
    order of the last decision; ``differing`` holds each compared row whose
    values differ between them: its ``row`` (a ``HandoverRow``), the ``label``
    the page names it by, and the ``values`` of each design (``not_written``
    where the design does not write it). The page marks the same rows
    (ADR-0063 4, 5). ``no_data_scope`` are the designs among them that state no
    data scope: a design handed over with others states one (ADR-0066 3), so
    the driver has it written before it asks for the check.
    ``left_for_analyst`` are the designs among them that a delegated check held
    back for the analyst: a review touched what they count (ADR-0088 2).
    ``ask_analyst`` are the designs the analyst is asked about even when the
    check is delegated, each with ``why``: ``left_for_analyst``, and
    ``scope_changed`` while fixing the scope is not delegated (ADR-0095 5). A
    delegated check judges the others alone: ``tree_io judge`` refuses at least these.

    The precheck of each (Epic 40): ``precheck_not_done`` are the designs whose
    record is missing, has no self-check or is stale, with that ``state`` and
    whether the probe is to run again (``needs_probe``); the driver asks for
    no check while it names one (US-3 AC 1). Of the designs it does not name,
    ``scope_changed`` gives each whose fixes moved what the data has to hold,
    with each such fix as the chat says it (``label``, ``before``, ``after``),
    and ``not_probed`` each source the probe did not read, with its ``reason``
    and the page's sentence for it (``why``). The chat says these as written.
    """
    tree = load_tree_model(theme_id, base_dir)
    # Read as render reads them, so the command and the page cannot disagree.
    notes = design_notes_of(theme_id, base_dir)
    require_linked_designs_exist(tree, notes)
    designs = _handover_designs(tree, notes, base_dir)
    return {
        "design_ids": [d.id for d in designs],
        "differing": [
            {
                "row": row.value,
                "label": HANDOVER_ROW_WORDS[row],
                "values": {d.id: d.values[row] for d in designs},
            }
            for row in differing_rows(designs)
        ],
        "no_data_scope": [d.id for d in designs if not d.states_scope],
        "left_for_analyst": [d.id for d in designs if AskWhy.left_for_analyst in d.ask],
        "ask_analyst": [
            {"design_id": d.id, "why": [why.value for why in d.ask]}
            for d in designs
            if d.ask
        ],
        "precheck_not_done": [
            {
                "design_id": d.id,
                "state": d.precheck.state,
                "needs_probe": d.precheck.needs_probe,
            }
            for d in designs
            if not d.precheck_done
        ],
        "scope_changed": [
            {"design_id": d.id, "changes": [_change_json(c) for c in d.scope_changes]}
            for d in designs
            if d.scope_changes
        ],
        "not_probed": [
            {
                "design_id": d.id,
                "source_id": s.source_id,
                "reason": s.not_probed.reason.value,
                "why": not_probed_text(s.not_probed),
            }
            for d in designs
            for s in d.probed
            if s.not_probed is not None
        ],
    }


def render_design(design_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict[str, Any]:
    """Write the page that holds the analysis note of *design_id* and say where the note is.

    With a tree for the theme the note sits in ``{theme_id}_tree.html``, which
    is rewritten: ``path``, ``anchor`` (the note in that page) and ``node_ids``
    (the questions that link the design, in tree order, possibly none). Without
    one it is ``render_design_note``'s standalone page and only ``path``.
    A tree that exists but is invalid is an error, never a fallback.
    """
    require_design(design_id, base_dir)
    # The theme is read from the file name, as designs_of_theme does for the page.
    theme_id = theme_of(design_id)
    if theme_id is None or not load_tree(theme_id, base_dir):
        return render_design_note(design_id, base_dir)
    tree = load_tree_model(theme_id, base_dir)
    path = render(theme_id, base_dir)["path"]
    return {
        "path": path,
        "anchor": note_anchor(design_id),
        "node_ids": [n.id for n in tree.nodes if design_id in n.design_ids],
    }
