"""Render a question tree as one self-contained HTML page (Epic 18, ADR-0024).

Pure: no I/O. ``tree_read.render`` (CLI: ``tree_io render``) reads the files
and hands the data in here.
The page has no script, no external resource and no timestamp, so the same
inputs give the same bytes. Interaction is ``<details>`` only.

Every string that reaches the page comes from analysts or models, so none of it
is trusted: see ``_html`` for how markup is told from text.

The page is built in six modules: this one lays out the sections,
``tree_render_cards`` draws the question tree card by card,
``tree_render_parts`` holds the context of a page and the parts the sections
share, ``tree_render_derived`` shows what ``tree_changes`` derives,
``tree_render_stage`` shows where each analysis stands, and ``tree_words``
holds the words and the legend.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

from insight_blueprint.models.tree import (
    Aim,
    Progress,
    QuestionNode,
    QuestionTree,
    TreeDecision,
    TreeDecisionKind,
)
from skills._shared._html import BASE_CSS, Html, el, join, page
from skills._shared.delegated_words import (
    JudgmentRow,
    first_said,
    judgments_html,
)
from skills._shared.design_note import NOTE_CSS
from skills._shared.handover import HandoverDesign
from skills._shared.strength_screen import ConfirmedScreen, StrengthScreen
from skills._shared.tree_check import CitedEvent, Violation
from skills._shared.tree_render_cards import (
    comments_after_analysis,
    grounds,
    node_notes,
    note_link,
    question_tree_section,
)
from skills._shared.tree_render_derived import (
    changes_section,
    left_out_sections,
)
from skills._shared.tree_render_handover import (
    HANDOVER_CSS,
    HANDOVER_SCRIPT,
    handover_section,
)
from skills._shared.tree_render_parts import (
    CheckFailed,
    Context,
    DesignSummary,
    Shown,
    current_round_meta,
    id_key,
    join_links,
    join_parts,
    link_to,
    mark_line,
    statement_list,
)
from skills._shared.tree_render_stage import (
    STAGE_CSS,
    asks_section,
    stage_parts,
)
from skills._shared.tree_render_strength import (
    STRENGTH_CSS,
    STRENGTH_SCRIPT,
    confirmed_section,
    strength_section,
)
from skills._shared.tree_words import (
    AIM_LABELS,
    BACK_TO_TREE,
    COUNTS_HEADING,
    CURRENT_ANSWER_HEADING,
    DECISION_LABELS,
    LINKED_NODES,
    MARK_WORDS,
    NEXT_CANDIDATES_HEADING,
    NEXT_QUESTION_HEADING,
    PROGRESS_WORDS,
    SUBJECT,
    Mark,
    closed_with_text,
    legend,
    reflection,
    revision_name,
    when_decided,
)

_TREE_CSS = """.legend { background: var(--panel); border: 1px solid var(--line); padding: .5rem 1rem; }
.tree, .tree ul, .derivation, .derivation ul {
  list-style: none; margin: 0; padding-left: 1.25rem;
  border-left: 1px solid var(--line);
}
.tree { padding-left: 0; border-left: 0; }
.derivation { padding-left: 0; border-left: 0; }
.tree li, .derivation li { margin: .6rem 0; }
.node, .design {
  background: var(--panel); border: 1px solid var(--line); border-left-width: 6px;
  padding: .4rem .7rem; overflow-wrap: anywhere;
}
.progress-not_started { border-left-color: var(--not-started); }
.progress-investigating { border-left-color: var(--investigating); }
.progress-analyzed { border-left-color: var(--analyzed); }
.progress { font-weight: 700; }
.mark { color: var(--mark); font-weight: 700; margin-right: .6rem; }
.statements { margin: .3rem 0; padding-left: 1.2rem; }
.kind { font-weight: 700; }
.view { font-weight: 700; color: var(--mark); }
.notice { border: 1px solid var(--investigating); padding: .4rem .8rem; }
.notes { margin: .3rem 0; padding-left: 1.2rem; }
.design-note { scroll-margin-top: 4rem; }
.branch {
  background: var(--panel); border: 1px dashed var(--line);
  padding: .4rem .7rem; overflow-wrap: anywhere;
}
.form-tag { font-weight: 700; margin-right: .4rem; }
.answer-heading { color: var(--muted); font-size: .9rem; margin-bottom: 0; }
.legend table { border-collapse: collapse; margin: .3rem 0; }
.legend th, .legend td { border: 1px solid var(--line); padding: .2rem .5rem; text-align: left; }
.now { background: var(--panel); border: 1px solid var(--line); padding: .2rem 1rem .6rem; }
.now h2 { margin-top: .6rem; }
.changes { border-left: 4px solid var(--mark); padding: .1rem .7rem; margin: .6rem 0; }
.changes h3, .changes h4 { margin: .3rem 0; font-size: 1rem; }
.changes .scroll { overflow-x: auto; }
.changes table { border-collapse: collapse; width: 100%; min-width: 38rem; margin: .4rem 0; }
.changes th, .changes td {
  border: 1px solid var(--line); padding: .3rem .5rem; text-align: left; vertical-align: top;
}
.changes tbody th { color: var(--mark); width: 7.5em; }
.changes td:nth-child(2) { width: 27%; }
.changes td ul { list-style: none; margin: 0; padding: 0; }
.changes blockquote { margin: .2rem 0 0; padding-left: .6rem; border-left: 3px solid var(--line); }
.changes .none { color: var(--muted); }
.uncited { border-left: 4px solid var(--investigating); padding: .1rem .7rem; margin: .6rem 0; }
.uncited-before, .cited-above {
  border-left: 4px solid var(--line); padding: .1rem .7rem; margin: .6rem 0;
}
.uncited h3, .uncited h4, .cited-above h4 { margin: .3rem 0; font-size: 1rem; }
.uncited-before summary { color: var(--muted); }
.closed { border-left: 4px solid var(--investigating); padding: .1rem .7rem; margin: .6rem 0; }
.grounds ul { margin: .2rem 0; }
.grounds blockquote { margin: .2rem 0; padding-left: .6rem; border-left: 3px solid var(--line); }
.uncited li, .uncited-before li, .cited-above li { margin: .4rem 0; }
.uncited blockquote, .uncited-before blockquote {
  margin: .2rem 0; padding-left: .6rem; border-left: 3px solid var(--line);
}
"""


def render_tree_html(
    tree: QuestionTree,
    designs: Mapping[str, DesignSummary],
    events: Mapping[str, CitedEvent],
    violations: Sequence[Violation] | CheckFailed,
    design_notes: Mapping[str, Html],
    *,
    shared: frozenset[str],
    handover: Sequence[HandoverDesign],
    strength: StrengthScreen | None = None,
    confirmed: ConfirmedScreen | None = None,
    upload: bool = False,
    judgments: Sequence[JudgmentRow] = (),
) -> str:
    """The page. *design_notes* maps a design id to the markup ``render_note`` returned.

    *shared* holds the cited ids two journal events share; a decision citing one
    shows neither text. *handover* holds the designs the check before a
    hand-over lays out, in order (``handover.to_hand_over``; ADR-0063).
    *strength* is the proposal of the round as ``strength_screen.screen_of``
    reads it; None when there is nothing to choose (ADR-0081). *confirmed* is
    what ``strength_screen.confirmed_of`` reads once the round is confirmed.
    With *upload*, the page ``/tree-upload`` sends: neither section holds what
    is said to the customer or asked by them (ADR-0081 7), and the check before a
    hand-over shows no value of a column the probe read (Story 40.4). *judgments* are the
    rows of every judgment the theme's delegation record holds or a mark names
    (``tree_words.judgment_rows``); none for a theme that holds no mark.
    """
    context = Context.of(tree, designs, events, violations, design_notes, shared)
    check = handover_section(context, handover, upload=upload)
    choosing = strength_section(strength, upload=upload)
    # A script only for the comments of the check and the choices of the
    # strength screen (ADR-0063 7, ADR-0081 6); each is a constant of its section.
    scripts = [
        script
        for section, script in ((check, HANDOVER_SCRIPT), (choosing, STRENGTH_SCRIPT))
        if section is not None
    ]
    body = join(
        [
            _header(tree),
            _check_notice(violations),
            # Both are the analyst's to do now: an analysis already running
            # waits on its answer, so it comes first.
            asks_section(context),
            check,
            choosing,
            None if upload else confirmed_section(confirmed),
            _subject_answer(context),
            _next_question(context),
            # What a check held back on a delegated judgment is read on return,
            # before the tree (US-5 AC 3).
            judgments_html(judgments),
            legend(),
            _counts(context),
            _decisions(context),
            _next_candidates(context),
            question_tree_section(context),
            _derivation(context),
            _design_notes(context),
        ]
    )
    return page(
        f"論点ツリー {tree.theme_id}",
        BASE_CSS + _TREE_CSS + STAGE_CSS + HANDOVER_CSS + STRENGTH_CSS + NOTE_CSS,
        body,
        "".join(scripts) or None,
    )


def _header(tree: QuestionTree) -> Html:
    revision = tree.current_revision()
    parts = [
        el("h1", f"論点ツリー {tree.theme_id}"),
        el("p", el("strong", f"{SUBJECT}: "), revision.question),
        *(el("p", line) for line in _aim_lines(revision.aim)),
    ]
    # A subject never revised says nothing of revisions (the analyst never reads 版).
    if len(tree.root_revisions) > 1:
        revised = len(tree.root_revisions) - 1
        parts += [
            el(
                "p",
                link_to("root-history", f"{SUBJECT}を{revised}回見直した"),
                class_="meta",
            ),
            _root_history(tree),
        ]
    return el("header", join(parts), id="header")


def _aim_lines(aim: Aim) -> list[str]:
    return [f"{label}: {getattr(aim, field)}" for label, field in AIM_LABELS[aim.kind]]


def _root_history(tree: QuestionTree) -> Html:
    rows = []
    for revision in tree.root_revisions:
        aim = "、".join(_aim_lines(revision.aim))
        rows.append(
            el(
                "li",
                f"{revision_name(revision.revision)}: {revision.question}（{aim}）",
                f" 理由: {revision.reason}" if revision.reason else "",
            )
        )
    return el(
        "details",
        el("summary", f"{SUBJECT}を見直した履歴"),
        el("ul", join(rows)),
        id="root-history",
    )


def _counts(context: Context) -> Html:
    found = Counter(context.progress.values())
    return el(
        "section",
        el("h2", COUNTS_HEADING),
        el(
            "p",
            join(
                el("span", f"{PROGRESS_WORDS[p][0]} {found[p]}", class_="count")
                # The furthest first, as below_text says the counts under a card.
                for p in reversed(Progress)
            ),
        ),
        id="counts",
    )


def _decision_kind(decision: TreeDecision) -> str:
    """The kind of a decision and when it was taken."""
    when = (
        ""
        if decision.kind is TreeDecisionKind.start
        else f"（{when_decided(decision.round)}）"
    )
    return f"{DECISION_LABELS[decision.kind]}{when}: "


def _decision_head(decision: TreeDecision) -> list[Html | str]:
    """The kind of a decision, when it was taken, and every node it names (ADR-0061)."""
    return [_decision_kind(decision), *join_links(decision.node_ids())]


def _decisions(context: Context) -> Html:
    rows = [
        el(
            "li",
            *_decision_head(d),
            f" {d.reason}{first_said(d)}",
            grounds(context, d),
        )
        for d in context.tree.decisions
    ]
    body = el("ul", join(rows)) if rows else el("p", "まだ決めていない。")
    return el("section", el("h2", "論点ツリーの決定"), body, id="decisions")


def _next_question(context: Context) -> Html:
    """The last decision: it names the question to look into next, and why."""
    tree = context.tree
    lines: list[Html | None]
    if not tree.decisions:
        lines = [el("p", "まだ決めていない。")]
    else:
        decision = tree.decisions[-1]
        latest = tree.current_round()
        # A reflection round written after the last decision still waits for its own.
        waiting = (
            f"{reflection(latest)}の後は、まだ決めていない。最後に決めたこと: "
            if decision.round < latest
            else None
        )
        named = join_parts(
            [link_to(n, n), f" {tree.node(n).question}"] for n in decision.node_ids()
        )
        lines = [
            el("p", waiting, _decision_kind(decision), *named),
            el("p", f"理由: {decision.reason}{first_said(decision)}"),
        ]
        lines.append(grounds(context, decision))
        if decision.kind is TreeDecisionKind.close:
            if stopped := tree.closed_with(decision):
                lines.insert(1, el("p", closed_with_text(stopped)))
            lines.append(
                el("p", f"区切ったので、{NEXT_QUESTION_HEADING}は決まっていない。")
            )
    return el(
        "section", join([el("h2", NEXT_QUESTION_HEADING), *lines]), id="next-question"
    )


def _checked_in_its_card(node: QuestionNode) -> Html:
    """In place of an answer that failed the check: its mark and its card."""
    return el(
        "p",
        el("span", MARK_WORDS[Mark.violating][0], class_="mark"),
        " ",
        link_to(node.id, f"{node.id} のカードで確かめる"),
    )


def _subject_answer(context: Context) -> Html:
    """The current answer to the subject and what it changed, ahead of everything else."""
    root = context.tree.root()
    answer = root.current_answer()
    parts: list[Html | None] = [el("h2", f"{SUBJECT}への{CURRENT_ANSWER_HEADING}")]
    match context.shown(root):
        case Shown.unanswered:
            parts.append(el("p", f"{SUBJECT}にはまだ答えていない。"))
        case Shown.violating:
            parts.append(_checked_in_its_card(root))
        case Shown.sound:
            assert answer is not None  # an answered node
            # The page says the subject's answer here first, so only here is it marked.
            parts += [
                mark_line(context, root, answer),
                statement_list(context, answer.statements, first_said=first_said),
                current_round_meta(context, answer),
                changes_section(context, root, "h3"),
            ]
    parts += left_out_sections(context, root, "h3")
    return el("section", join(parts), class_="now", id="subject-answer")


def _check_notice(violations: Sequence[Violation] | CheckFailed) -> Html | None:
    if not isinstance(violations, CheckFailed):
        return None
    return el(
        "p",
        f"答えを記録と照らして確かめられなかった（{violations.message}）。"
        "答えが記録と合うかは確かめていない。",
        class_="notice",
        id="check-notice",
    )


def _next_candidates(context: Context) -> Html:
    items = [
        el(
            "li",
            el("strong", link_to(node.id, node.id)),
            f" {node.question}",
            node_notes(node) or el("p", "まだメモは無い。", class_="note"),
        )
        for node in context.tree.untouched_nodes()
    ]
    return el(
        "section",
        el("h2", NEXT_CANDIDATES_HEADING),
        el(
            "p",
            "分析設計をまだ結んでいない論点。人に聞く問いと、聞いてきた答えを添える。",
            class_="note",
        ),
        el("ul", join(items)) if items else el("p", "着手していない論点は無い。"),
        id="next-candidates",
    )


def _derivation(context: Context) -> Html:
    designs = context.designs
    children: dict[str, list[str]] = {}
    for design in designs.values():
        parent_id = design.parent_id
        if parent_id is not None and parent_id in designs:
            children.setdefault(parent_id, []).append(design.id)
    shown: set[str] = set()

    def branch(design_id: str) -> Html:
        shown.add(design_id)
        design = designs[design_id]
        nodes = context.linked_by.get(design_id, [])
        facts: list[Html | str] = [
            *stage_parts(design),
            "　",
            # A linked design shows its count on its card; one linked to no node has
            # no card, so its count goes here. Each count is on the page once.
            *([] if nodes else comments_after_analysis(design.comments_after_analysis)),
            note_link(design_id),
            "　",
        ]
        facts += (
            [f"{LINKED_NODES}: ", *(join_links(nodes))]
            if nodes
            else ["論点に結んでいない"]
        )
        if design.parent_id is not None and design.parent_id not in designs:
            facts.append(f"　派生元: {design.parent_id}")
        below = [
            c for c in sorted(children.get(design_id, []), key=id_key) if c not in shown
        ]
        return el(
            "li",
            el(
                "div",
                el("p", el("strong", design.id), f" {design.title}"),
                el("p", *facts, class_="meta"),
                class_="design",
            ),
            el("ul", join(branch(c) for c in below)) if below else None,
            id=f"design-{design_id}",
        )

    top = [
        d for d in sorted(designs, key=id_key) if designs[d].parent_id not in designs
    ]
    items = [branch(d) for d in top]
    # A cycle of parents has no top-level design; show its members anyway.
    items += [branch(d) for d in sorted(designs, key=id_key) if d not in shown]
    body = (
        el("ul", join(items), class_="derivation")
        if items
        else el("p", "分析設計はまだ無い。")
    )
    return el(
        "section",
        el("h2", "分析設計の派生"),
        el(
            "p",
            "分析設計の parent_id で辿る親子。論点の親子とは別の構造。",
            class_="note",
        ),
        body,
        id="derivation",
    )


def _back_links(context: Context, design_id: str) -> Html:
    nodes = context.linked_by.get(design_id, [])
    parts: list[Html | str] = [link_to("question-tree", BACK_TO_TREE)]
    if nodes:
        parts += [f"　{LINKED_NODES}: ", *join_links(nodes)]
    return el("p", *parts, class_="meta")


def _design_notes(context: Context) -> Html:
    # The back link sits above and below a note: the note is long, so the way
    # back must be in reach from both ends.
    blocks = [
        join(
            [
                _back_links(context, design_id),
                context.design_notes[design_id],
                _back_links(context, design_id),
            ]
        )
        for design_id in sorted(context.designs, key=id_key)
    ]
    return el(
        "section",
        el("h2", "分析設計ごとの分析ノート"),
        join(blocks) if blocks else el("p", "分析ノートはまだ無い。"),
        id="design-notes",
    )
