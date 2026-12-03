"""Reads of the question tree of a theme (Epic 18, ADR-0024).

Reads of the canonical file ``.insight/themes/{theme_id}_tree.yaml`` and of
the designs and journals it links to. Nothing here writes the canonical file:
``progress`` and ``position`` derive from the status of the linked designs, and
``render`` writes only the generated view ``{theme_id}_tree.html`` next to it. The page
is built by ``tree_render`` and is never edited.

``report`` writes the final report ``reports/{theme_id}.md``, also generated and
never edited.

Writes go through ``tree_io``, which also carries the CLI for these reads.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, cast

from pydantic import BaseModel

from insight_blueprint.models.analysis_stage import (
    OFF_THE_WALK,
    SETTLED,
    AnalysisStage,
)
from insight_blueprint.models.common import THEME_ID_PATTERN
from insight_blueprint.models.design import AnalysisDesign, DesignStatus
from insight_blueprint.models.proposal import RoundProposal, StrengthChoice
from insight_blueprint.models.tree import (
    Answer,
    Progress,
    QuestionNode,
    QuestionTree,
    TreeDecisionKind,
    design_id_of,
)
from insight_blueprint.validate import validate_tree_schema
from skills._shared._atomic import atomic_write_text
from skills._shared.design_check import check_reading
from skills._shared.design_io import (
    DEFAULT_BASE_DIR,
    designs_of_theme,
    journal_events,
    load_design,
    read_yaml,
    stage_reading,
    theme_of,
)
from skills._shared.design_note import DesignNote, note_anchor, render_note
from skills._shared.design_note_read import load_design_note, render_design_note
from skills._shared.handover import HandoverDesign, differing_rows, to_hand_over
from skills._shared.strength_chat import (
    figures_of,
    said_after,
    said_after_writing,
    said_before,
    said_for_review,
)
from skills._shared.strength_screen import (
    NextOption,
    StrengthScreen,
    confirmed_of,
    screen_of,
)
from skills._shared.strength_words import before_sending
from skills._shared.theme_report import (
    ReportDesign,
    ReportNode,
    ThemeReport,
    render_report,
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
    current_cites,
    designs_without_verdict,
    reported,
)
from skills._shared.tree_proposal import load_proposal
from skills._shared.tree_render import (
    CheckFailed,
    DesignSummary,
    render_tree_html,
)
from skills._shared.tree_words import HANDOVER_ROW_WORDS


def tree_path(theme_id: str, base_dir: Path) -> Path:
    """The canonical file of the tree of *theme_id*."""
    # theme_id becomes part of a path, so it is checked before any I/O.
    if not THEME_ID_PATTERN.fullmatch(theme_id):
        raise ValueError(f"Invalid theme_id '{theme_id}': must match [A-Z][A-Z0-9]*")
    return Path(base_dir) / "themes" / f"{theme_id}_tree.yaml"


def load_tree(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict:
    """Load ``{theme_id}_tree.yaml`` as a dict; {} if absent."""
    return read_yaml(tree_path(theme_id, base_dir))


def named_like_its_file(model: QuestionTree, theme_id: str) -> QuestionTree:
    """*model*, if it names the theme its file is named after."""
    if model.theme_id != theme_id:
        raise ValueError(
            f"theme_id: '{model.theme_id}' does not match the file name "
            f"({theme_id}_tree.yaml)"
        )
    return model


def load_tree_model(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> QuestionTree:
    """The validated tree of *theme_id*.

    Raises ValueError for an invalid theme id, a missing tree, a tree that
    fails its schema, or a tree that names another theme.
    """
    tree = load_tree(theme_id, base_dir)
    if not tree:
        raise ValueError(f"Theme '{theme_id}' has no question tree")
    return named_like_its_file(validate_tree_schema(tree), theme_id)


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


_UNMARKED = (("analyst_view", False), ("strength", None))


def _view_where_marked(value: object) -> object:
    """*value* with the marks of a statement left out where it holds none.

    A statement is shown as the tree file holds it: ``analyst_view`` only
    where marked, ``strength`` only where chosen. Every other field stays,
    default or not.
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
    and ``screen``, whether the screen is shown now (ADR-0078 9, 10).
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
        )
    return events, duplicated


def _design_notes(theme_id: str, base_dir: Path) -> dict[str, DesignNote]:
    """The note of every design of the theme, keyed by the id of its file name.

    One design that cannot be built stops the whole page.
    """
    return {
        design_id: _note_of(design_id, base_dir)
        for design_id in designs_of_theme(theme_id, base_dir)
    }


def _note_of(design_id: str, base_dir: Path) -> DesignNote:
    """The note of *design_id*; an error names the design whose note failed."""
    try:
        return load_design_note(design_id, base_dir)
    except ValueError as exc:
        reason = " ".join(str(exc).split())
        raise ValueError(
            f"analysis note of '{design_id}' cannot be built: {reason}"
        ) from exc


def _require_linked_designs_exist(tree: QuestionTree, designs: Iterable[str]) -> None:
    """Progress is derived from linked designs, so each must exist."""
    known = set(designs)
    for node in tree.nodes:
        for design_id in node.design_ids:
            if design_id not in known:
                raise ValueError(f"design '{design_id}' not found")


def render(
    theme_id: str, base_dir: Path = DEFAULT_BASE_DIR, *, upload: bool = False
) -> dict[str, str]:
    """Write ``{theme_id}_tree.html`` from the canonical tree and return its path.

    With *upload*, write ``{theme_id}_tree_upload.html`` instead: the page
    ``/tree-upload`` sends, with nothing said to the customer or asked by them
    (ADR-0081 7). The page of this machine is left as it is.

    The HTML is generated, never edited: the same tree, designs and journals give
    the same bytes. A linked design that no longer exists is an error (as in
    ``progress``) and nothing is written. Once the page is written, the
    standalone page ``notes/{id}.html`` of each design it holds is removed.

    A stale answer is not stored as withdrawn, so the page is where it shows. A
    cited id of an answer that two events share stops the check, not the page:
    it says so on the page. A decision that cites such an id shows neither
    event and stops nothing. A journal that cannot be read stops ``render``, so the analyst is
    told which file to fix.
    """
    tree = load_tree_model(theme_id, base_dir)
    design_notes = _design_notes(theme_id, base_dir)
    _require_linked_designs_exist(tree, design_notes)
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
            *_proposal_cites(proposal),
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
        handover=_handover_designs(tree, design_notes),
        strength=screen_of(
            tree,
            proposal,
            design_notes,
            events,
            designs_without_verdict(proposal.design_ids(), base_dir)
            if proposal
            else frozenset(),
            _analysed_by_text(tree, base_dir) if proposal else {},
        ),
        confirmed=confirmed_of(tree, proposal),
        upload=upload,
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
    return {"path": str(path)}


def strength_screen_of(
    theme_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> StrengthScreen | None:
    """The strength screen of the round, as the tree page shows it; None without one."""
    tree = load_tree_model(theme_id, base_dir)
    proposal = load_proposal(theme_id, base_dir)
    if proposal is None:
        return None
    design_notes = _design_notes(theme_id, base_dir)
    _require_linked_designs_exist(tree, design_notes)
    events, _ = cited_events(tuple(_proposal_cites(proposal)), base_dir)
    return screen_of(
        tree,
        proposal,
        design_notes,
        events,
        designs_without_verdict(proposal.design_ids(), base_dir),
        _analysed_by_text(tree, base_dir),
    )


def _analysed_by_text(tree: QuestionTree, base_dir: Path) -> dict[str, tuple[str, ...]]:
    """``analysed_since_of`` by the text of each statement, as the screen names them."""
    return {
        found.statement.text: found.node_ids
        for found in analysed_since_of(tree, base_dir)
    }


def chat(
    theme_id: str,
    *,
    reply: dict[str, Any] | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """What the chat says of the strength screen: the page's sentences, as lines (US-5).

    Without *reply*, ``text`` is what the page lays out and the shape of the
    reply, and ``figures`` names the file of each figure and the line said
    before it is sent. With *reply*, the analyst's choices (``round``,
    ``choices`` by sentence number, ``set_aside`` as design id to reason,
    ``removed`` as the texts of the kept statements taken out),
    ``text`` is the proposal from the records and what each choice writes, or
    what the reply still lacks. Once it lacks nothing, ``not_used_yet`` holds
    the payload of ``design_io not-used-yet`` for each analysis set aside and
    ``confirm`` the reply as ``tree_io confirm`` takes it (with ``view``, when
    the reply holds one); both are None until then. A reply with ``review``
    chooses nothing: ``review`` names the analyses to review first, and
    ``confirm`` stays None. ``decision`` holds what ``tree_io decide`` takes
    when the reply names the next decision with its reason, and None
    otherwise (US-8 AC 5). Writes nothing.

    Once the round is confirmed, ``text`` without *reply* is what the chat says
    after writing (US-8 AC 1-3), and ``figures`` is empty.
    """
    screen = strength_screen_of(theme_id, base_dir)
    if screen is None and reply is None:
        confirmed = confirmed_of(
            load_tree_model(theme_id, base_dir), load_proposal(theme_id, base_dir)
        )
        if confirmed is not None:
            return {"text": said_after_writing(confirmed), "figures": []}
    if screen is None:
        raise ValueError(
            f"no proposal of {theme_id} for this round: write one with propose"
        )
    if reply is None:
        notebooks = (Path(base_dir) / "notebooks").resolve()
        figures = []
        for shown in figures_of(screen):
            path = str(notebooks / shown.figure.file)
            figures.append(
                {
                    "design_id": shown.design_id,
                    "number": shown.figure.number,
                    "path": path,
                    "before_sending": before_sending(
                        shown.design_id, shown.figure, path
                    ),
                }
            )
        return {"text": said_before(screen), "figures": figures}
    if reply.get("round") != screen.round:
        raise ValueError(
            f"the reply answers round {reply.get('round')}, and the screen asks "
            f"round {screen.round}: take the reply to this screen"
        )
    review = _listed(reply, "review")
    if review:
        return {
            "text": said_for_review(screen, review),
            "review": review,
            "not_used_yet": None,
            "confirm": None,
            "decision": None,
        }
    choices: dict[int, StrengthChoice] = {}
    for number, choice in _strings(reply, "choices").items():
        if not number.isdigit() or str(int(number)) != number:
            raise ValueError(f"choices: sentence {number} is not a number from 1")
        choices[int(number)] = StrengthChoice(choice)
    set_aside = _strings(reply, "set_aside")
    view = reply.get("view")
    if view is not None and not isinstance(view, dict):
        raise ValueError("view: the statement of the analyst's view, as an object")
    removed = _texts(reply, "removed")
    decision = _decision(screen, reply)
    said = said_after(
        screen,
        choices,
        set_aside,
        removed,
        with_view=view is not None,
        decision=decision,
    )
    if said.choices is None:
        return {
            "text": said.text,
            "review": [],
            "not_used_yet": None,
            "confirm": None,
            "decision": None,
        }
    # The one place the reply of the chat becomes what the confirmation takes:
    # the marks with their reasons, and the reply as ``tree_io confirm`` reads it.
    confirm = {
        "round": screen.round,
        "choices": {str(n): c.value for n, c in sorted(said.choices.items())},
        "set_aside": list(set_aside),
    }
    if removed:
        confirm["removed"] = removed
    if view is not None:
        confirm["view"] = view
    return {
        "text": said.text,
        "review": [],
        "not_used_yet": [
            {"id": design_id, "content": " ".join(why.split())}
            for design_id, why in set_aside.items()
        ],
        "confirm": confirm,
        # What ``tree_io decide`` takes once the answers are written (US-8 AC 5).
        "decision": None
        if decision is None
        else {
            "kind": decision[0].kind.value,
            "node_id": decision[0].node_id,
            "reason": decision[1],
        },
    }


def _decision(
    screen: StrengthScreen, reply: Mapping[str, Any]
) -> tuple[NextOption, str] | None:
    """The option of the screen the reply names for the next decision, with its reason."""
    given = reply.get("decision")
    if given is None:
        return None
    if not isinstance(given, dict) or not all(
        isinstance(given.get(k), str) for k in ("kind", "node_id", "reason")
    ):
        raise ValueError("decision: an object of kind, node_id and reason")
    for option in screen.next_options:
        if (option.kind.value, option.node_id) == (given["kind"], given["node_id"]):
            # One reason for the line said and for the decision written.
            return option, " ".join(given["reason"].split())
    raise ValueError(
        f"decision: {given['kind']} {given['node_id']} is not offered on this screen"
    )


def _strings(reply: Mapping[str, Any], name: str) -> dict[str, str]:
    """The object *name* of *reply*, each key and value a string; empty when absent."""
    given = reply.get(name) or {}
    if not isinstance(given, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in given.items()
    ):
        raise ValueError(f"{name}: an object whose keys and values are strings")
    return given


def _listed(reply: Mapping[str, Any], name: str) -> list[str]:
    return _strings_listed(reply, name, "design ids")


def _texts(reply: Mapping[str, Any], name: str) -> list[str]:
    return _strings_listed(reply, name, "the texts of statements")


def _strings_listed(reply: Mapping[str, Any], name: str, what: str) -> list[str]:
    given = reply.get(name) or []
    if not isinstance(given, list) or not all(isinstance(v, str) for v in given):
        raise ValueError(f"{name}: a list of {what}")
    return list(dict.fromkeys(given))


def _proposal_cites(proposal: RoundProposal | None) -> Iterator[str]:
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
    tree: QuestionTree, notes: Mapping[str, DesignNote]
) -> list[HandoverDesign]:
    """The designs the check before a hand-over lays out: the page and the command read these."""
    chosen = to_hand_over(tree, {d: note.stage for d, note in notes.items()})
    return [HandoverDesign.of(notes[d].design) for d in chosen]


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
    """
    tree = load_tree_model(theme_id, base_dir)
    # Read as render reads them, so the command and the page cannot disagree.
    notes = _design_notes(theme_id, base_dir)
    _require_linked_designs_exist(tree, notes)
    designs = _handover_designs(tree, notes)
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


class ReportStop(StrEnum):
    """Why no report is written."""

    no_tree = "no_tree"
    no_root_answer = "no_root_answer"
    violations = "violations"


def _root_answer(tree: QuestionTree) -> Answer | None:
    """The answer of the root, if it was given under the current root revision."""
    answer = tree.root().current_answer()
    if answer is None or answer.root_revision != tree.current_revision().revision:
        return None
    return answer


def _linked_notes(tree: QuestionTree, base_dir: Path) -> dict[str, DesignNote]:
    """The note of every linked design, in tree order, each once.

    The report reads a design the way its analysis note does, so the two cannot
    disagree (ADR-0039).
    """
    notes: dict[str, DesignNote] = {}
    for node in tree.nodes:
        for design_id in node.design_ids:
            if design_id not in notes:
                notes[design_id] = _note_of(design_id, base_dir)
    return notes


def _add_design_records(
    records: dict[str, CitedEvent], designs: Iterable[ReportDesign]
) -> None:
    """Add the events the report quotes from each design, as its own journal holds them.

    Their ids are not checked like the cites of an answer, so the text comes
    from the journal the report quotes, never from the journal an id names. An
    id that already stands for another text would show two texts under one id.
    An event without an id could not be cited at all.
    """
    for design in designs:
        for event in (*design.conclude_events, *design.contradicting_evidence):
            if not event.id:
                raise ValueError(
                    f"journal of '{design.id}': a '{event.type}' event has no id, "
                    "and the report cites each event by its id"
                )
            record = CitedEvent(event.id, event.type, event.direction, event.content)
            known = records.setdefault(event.id, record)
            if (known.type, known.content) != (record.type, record.content):
                raise ValueError(
                    f"journal of '{design.id}': event id '{event.id}' also stands "
                    "for another event the report cites"
                )


def _report_node(
    node: QuestionNode,
    progress: Mapping[str, Progress],
    below: Mapping[str, Counter[Progress]],
) -> ReportNode:
    return ReportNode(
        id=node.id,
        question=node.question,
        parent=node.parent_question_id or "",
        contribution=node.contribution,
        progress=progress.get(node.id),
        answer=node.current_answer(),
        design_ids=tuple(node.design_ids),
        next_candidate=node.next_candidate,
        below=below[node.id],
    )


def _theme_report(
    tree: QuestionTree,
    root_answer: Answer,
    cited: dict[str, CitedEvent],
    base_dir: Path,
) -> ThemeReport:
    """The report of *tree*.

    *cited* are the events the check read: the report quotes what it passed.
    """
    notes = _linked_notes(tree, base_dir)
    root = tree.root()
    # The rule the page shows (ADR-0057), so the two cannot disagree.
    progress = tree.progress({d: note.stage for d, note in notes.items()})
    below = tree.progress_below(progress)
    nodes = tuple(_report_node(n, progress, below) for n in tree.nodes if n is not root)
    designs = tuple(ReportDesign.of(note) for note in notes.values())
    # Two designs may read the same source; the report lists it once.
    sources = tuple(dict.fromkeys(s for note in notes.values() for s in note.sources))
    records = dict(cited)
    _add_design_records(records, designs)
    revision = tree.current_revision()
    return ThemeReport(
        theme_id=tree.theme_id,
        root_id=root.id,
        root_question=revision.question,
        aim=revision.aim,
        round=tree.current_round(),
        root_revision=revision.revision,
        answer=root_answer,
        nodes=nodes,
        designs=designs,
        sources=sources,
        decision=tree.decisions[-1] if tree.decisions else None,
        closed_with=tuple(tree.closed_with(tree.decisions[-1]))
        if tree.decisions
        else (),
        records=records,
    )


def report(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> dict[str, Any]:
    """Write ``reports/{theme_id}.md`` from the records of the theme, unless it cannot be trusted.

    Nothing is written, and an older report is left as it is, when the theme has
    no tree, when its root has no answer under the current root revision, or when
    the check finds a violation on any node. The result then holds ``reasons``,
    each with its ``kind`` (a ``ReportStop``) and a ``message``.

    A tree that fails its schema, a journal that cannot be read and a cited id
    that two events share stay errors. So does a linked design that no longer
    exists, as in ``progress``. A linked design that is not finished does not
    stop the report: ``unfinished_designs`` names it, and ``stopped_designs``
    names a stopped one, which is not counted as unfinished. ``round`` is the last
    reflection round of the tree, ``root_answer_round`` the one that wrote the
    answer to the root.
    """
    if not load_tree(theme_id, base_dir):
        return {
            "written": False,
            "reasons": [
                {
                    "kind": ReportStop.no_tree,
                    "message": f"Theme '{theme_id}' has no question tree",
                }
            ],
        }
    tree = load_tree_model(theme_id, base_dir)
    reasons: list[dict[str, Any]] = []
    root_answer = _root_answer(tree)
    if root_answer is None:
        revision = tree.current_revision().revision
        reasons.append(
            {
                "kind": ReportStop.no_root_answer,
                "message": f"The root of theme '{theme_id}' has no answer given "
                f"under root revision {revision}",
            }
        )
    # Read once: a journal rewritten between the check and the report would
    # put a number the check never saw into the report.
    events, duplicated = cited_events(current_cites(tree), base_dir)
    violations = check_cited(tree, events, duplicated, base_dir)
    if violations:
        reasons.append(
            {
                "kind": ReportStop.violations,
                "message": f"The answers of theme '{theme_id}' have "
                f"{len(violations)} violation(s) of the cited-answer check",
                "violations": [reported(v) for v in violations],
            }
        )
    if reasons or root_answer is None:
        return {"written": False, "reasons": reasons}

    theme_report = _theme_report(tree, root_answer, events, base_dir)
    report_path = Path(base_dir) / "reports" / f"{theme_id}.md"
    atomic_write_text(report_path, render_report(theme_report))
    return {
        "written": True,
        "path": str(report_path),
        "figures": theme_report.figures(),
        "round": theme_report.round,
        # A later round may have answered other nodes only, so the last round
        # does not say how old the answer to the root is.
        "root_answer_round": root_answer.round,
        # By the stage: a stopped design has no conclusion to wait for, so the
        # analyst reads it apart. One not used yet has none either and is not
        # over, so it is listed here, though position does not wait for it.
        "unfinished_designs": [
            d.id for d in theme_report.designs if d.stage not in SETTLED
        ],
        "stopped_designs": [
            d.id for d in theme_report.designs if d.stage is AnalysisStage.stopped
        ],
    }
