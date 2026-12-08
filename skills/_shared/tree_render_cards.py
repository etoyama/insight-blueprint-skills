"""The question tree of the page: a card for each question and its designs (#295).

Split out of ``tree_render``, which lays out the sections of the page.
"""

from __future__ import annotations

from collections.abc import Sequence

from insight_blueprint.models.analysis_stage import SETTLED, AnalysisStage
from insight_blueprint.models.tree import (
    Answer,
    QuestionNode,
    QuestionTree,
    TreeDecision,
    TreeDecisionKind,
    design_id_of,
)
from skills._shared._html import Html, el, join
from skills._shared.design_note import note_anchor
from skills._shared.design_note_reviews import AFTER_ANALYSIS
from skills._shared.design_note_words import FORM_WORDS, direction_gloss
from skills._shared.tree_check import Violation
from skills._shared.tree_render_derived import (
    changes_section,
    left_out_sections,
    pointers_to_the_top,
    used_above_section,
)
from skills._shared.tree_render_parts import (
    Context,
    DesignSummary,
    Shown,
    answer_lines,
    current_round_meta,
    id_key,
    link_to,
    mark_line,
    result_lines,
    statement_item,
    word_of,
)
from skills._shared.tree_render_stage import (
    check_lines,
    stage_notes,
    stage_parts,
)
from skills._shared.tree_words import (
    CURRENT_ANSWER_HEADING,
    DESIGN_TAG,
    GROUNDS_WORDS,
    NO_GROUNDS_WORDS,
    NOTE_LABELS,
    OPEN_EVIDENCE,
    OPEN_NOTE,
    PROGRESS_WORDS,
    RESULT_WORD,
    SHARED_ID_WORDS,
    STAGE_LABEL,
    VIOLATION_WORDS,
    before_revision,
    below_text,
    closed_text,
    reflection,
)


def _newest_first(group: list[DesignSummary]) -> list[DesignSummary]:
    naive = [d for d in group if d.created_at.tzinfo is None]
    if naive and len(naive) != len(group):
        aware = next(d for d in group if d.created_at.tzinfo is not None)
        # Which zone a bare time means is unknowable, so no order is guessed.
        raise ValueError(
            f"created_at of '{naive[0].id}' has no time zone but that of "
            f"'{aware.id}' has one: they cannot be ordered"
        )
    return sorted(group, key=lambda d: (d.created_at, id_key(d.id)), reverse=True)


def _card_order(designs: list[DesignSummary]) -> list[DesignSummary]:
    """Unfinished designs, then finished ones, then stopped ones; the newest first in each.

    A stopped analysis is never resumed (ADR-0064), so it is read last.
    """
    groups = (
        [d for d in designs if d.stage not in SETTLED],
        [d for d in designs if d.stage is AnalysisStage.finished],
        [d for d in designs if d.stage is AnalysisStage.stopped],
    )
    return [d for group in groups for d in _newest_first(group)]


def note_link(design_id: str) -> Html:
    return link_to(note_anchor(design_id), OPEN_NOTE)


def node_notes(node: QuestionNode) -> Html | None:
    note = node.next_candidate
    if note is None:
        return None
    rows = [
        el("li", f"{label}: {getattr(note, field)}")
        for field, label in NOTE_LABELS
        if getattr(note, field)
    ]
    if note.answer:
        rows.append(
            el(
                "li",
                f"聞いてきた答え: {note.answer}"
                f"（{note.answered_by}、{note.answered_at}）",
            )
        )
    return el("ul", join(rows), class_="notes")


def question_tree_section(context: Context) -> Html:
    tree = context.tree

    def branch(node: QuestionNode) -> Html:
        designs = [
            el("li", _design_card(context, node, design))
            for design in _card_order([context.designs[d] for d in node.design_ids])
        ]
        below = [branch(c) for c in tree.children(node.id)]
        items = designs + below
        return el(
            "li",
            _node_card(context, node),
            el("ul", join(items)) if items else None,
            id=node.id,
        )

    return el(
        "section",
        el("h2", "論点ツリー"),
        el("ul", branch(tree.root()), class_="tree"),
        id="question-tree",
    )


def comments_after_analysis(count: int) -> list[str]:
    """The count of the result review's comments; nothing when there is none."""
    return [f"{AFTER_ANALYSIS} コメント: {count} 件", "　"] if count else []


def _design_card(context: Context, node: QuestionNode, design: DesignSummary) -> Html:
    """The full card under the first node on the page; a short row under the others."""
    first = context.linked_by[design.id][0]
    if first != node.id:
        return el(
            "div",
            el(
                "p",
                el("strong", design.id),
                "　",
                *stage_parts(design),
                "　",
                link_to(first, f"{first} の下に出ている"),
                class_="meta",
            ),
            class_=f"branch form-{design.form.value}",
        )
    statement = FORM_WORDS[design.form].statement
    return el(
        "div",
        el(
            "p",
            el("span", f"{DESIGN_TAG}{design.intent}", class_="form-tag"),
            el("strong", link_to(f"design-{design.id}", design.id)),
            f" {design.title}",
        ),
        el("p", f"{statement}: {design.statement}") if design.statement else None,
        el(
            "p",
            f"{STAGE_LABEL}: ",
            *stage_parts(design),
            "　",
            *comments_after_analysis(design.comments_after_analysis),
            note_link(design.id),
            class_="meta",
        ),
        join(stage_notes(design)),
        join(check_lines(design)),
        class_=f"branch form-{design.form.value}",
    )


def _progress_meta(context: Context, node: QuestionNode) -> list[Html | str]:
    """The progress word, the counts of the nodes under *node*, or both (ADR-0057)."""
    parts: list[Html | str] = []
    progress = context.progress.get(node.id)
    if progress is not None:
        parts += ["進捗: ", el("span", PROGRESS_WORDS[progress][0], class_="progress")]
    found = context.below[node.id]
    if found:
        parts += [
            "　" if parts else "",
            el(
                "span",
                below_text(node.is_root, found),
                class_="below",
            ),
        ]
    return parts


def _closed(context: Context, node: QuestionNode) -> Html | None:
    """The round a question was closed after, and why (ADR-0057)."""
    decision = context.closed_by(node)
    if decision is None:
        return None
    return el(
        "div",
        el("p", closed_text(decision, node.id)),
        grounds(context, decision),
        class_="closed",
    )


def _node_card(context: Context, node: QuestionNode) -> Html:
    meta = _progress_meta(context, node)
    if not node.is_root:
        meta.append(f"　寄与: {node.contribution}")
    if node.origin_event_id is not None:
        meta.append(f"　発見元: {node.origin_event_id}")
    answer = node.current_answer()
    violated = context.violations.get(node.id, ())
    # The subject's answer, what it changed and what it leaves out lead the page.
    subject = node.is_root
    parts: list[Html | None] = [
        el("p", el("strong", node.id), f" {node.question}"),
        el("p", *meta, class_="meta"),
    ]
    match context.shown(node):
        case Shown.unanswered:
            parts.append(el("p", "まだ答えていない"))
        case Shown.violating:
            assert answer is not None  # an answered node
            parts += [
                mark_line(context, node, answer),
                current_round_meta(context, answer),
            ]
        case Shown.sound:
            assert answer is not None  # an answered node
            # The subject's answer above holds the marks (tree_render._subject_answer).
            parts += answer_lines(
                context, node, answer, heading=CURRENT_ANSWER_HEADING, marked=False
            )
            if not subject:
                parts.append(changes_section(context, node, "h4"))
            parts.append(used_above_section(context, node, answer))
    parts.append(_closed(context, node))
    if subject:
        parts += pointers_to_the_top(context, node)
    else:
        parts += left_out_sections(context, node, "h4")
    parts += [node_notes(node), _evidence(context, node, violated)]
    # The border colour is a progress word's: a node shown by its counts has none.
    progress = context.progress.get(node.id)
    colour = "" if progress is None else f" progress-{progress.value}"
    return el("div", join(parts), class_=f"node{colour}")


def _evidence(
    context: Context, node: QuestionNode, violated: Sequence[Violation]
) -> Html:
    answer = node.current_answer()
    sections: list[Html] = []
    if answer is not None:
        if violated:
            sections += [
                el("h4", "記録と合わない点"),
                el(
                    "ul",
                    join(_violation(v) for v in violated),
                ),
                el(
                    "details",
                    el("summary", "記録と合わなかった答えの文"),
                    _cited_statements(context, answer),
                ),
            ]
        else:
            sections += [
                el("h4", f"{CURRENT_ANSWER_HEADING}の根拠"),
                _cited_statements(context, answer),
            ]
        earlier = list(reversed(node.answers[:-1]))
        if earlier:
            sections.append(el("h4", "前の振り返りの答え"))
            sections += [_earlier_answer(context.tree, a) for a in earlier]
    if not sections:
        sections.append(el("p", "まだ根拠は無い。"))
    return el("details", el("summary", f"{node.id} の{OPEN_EVIDENCE}"), join(sections))


def _violation(violation: Violation) -> Html:
    word = VIOLATION_WORDS[violation.kind]
    return el(
        "li",
        f"文 {violation.statement}: {word}（{violation.kind}）",
        el("blockquote", violation.text),
    )


def _cited_statements(context: Context, answer: Answer) -> Html:
    return el(
        "ul",
        join(
            statement_item(
                s,
                el("ul", join(_cited_event(context, c) for c in s.cites)),
                marked=False,
            )
            for s in answer.statements
        ),
    )


def _cited_event(context: Context, event_id: str) -> Html:
    event = context.events.get(event_id)
    if event is None:
        return el("li", f"journal に見つからない出来事 {event_id}")
    design_id = design_id_of(event_id)
    parts: list[Html | str] = [
        el("strong", event_id),
        " design: ",
        link_to(f"design-{design_id}", design_id),
    ]
    if event.type:
        parts.append(f" type: {event.type}")
    design = context.designs.get(design_id)
    form = None if design is None else design.form
    # An exploration holds no hypothesis, so no direction leans on one (ADR-0051).
    if event.direction and (form is None or form.judges):
        gloss = None if form is None else direction_gloss(form, event.direction)
        parts.append(
            f" direction: {event.direction}" + (f"（{gloss}）" if gloss else "")
        )
    parts.append(el("blockquote", event.content))
    return el("li", *parts)


def _round_meta(tree: QuestionTree, answer: Answer) -> Html:
    """The round of an earlier answer: it carries no mark, so it says its subject."""
    before = before_revision(tree, answer.root_revision)
    tail = f"（{before}）" if before else ""
    return el("p", f"{reflection(answer.round)}{tail}", class_="meta")


def _earlier_answer(tree: QuestionTree, answer: Answer) -> Html:
    return el(
        "div",
        _round_meta(tree, answer),
        el(
            "ul",
            join(
                statement_item(s, f"（引用: {', '.join(s.cites)}）", marked=False)
                for s in answer.statements
            ),
        ),
    )


def grounds(context: Context, decision: TreeDecision) -> Html | None:
    """What the reason of *decision* rests on, or that it names nothing (ADR-0058).

    The first decision comes before any analysis, so it is not told to cite.
    """
    if not decision.cites:
        if decision.kind is TreeDecisionKind.start:
            return None
        return el("p", NO_GROUNDS_WORDS, class_="meta")
    # The event kept for a shared id may not be the one cited, so it names no word.
    words = list(
        dict.fromkeys(
            RESULT_WORD if c in context.shared else word_of(context, c)
            for c in decision.cites
        )
    )
    rows = [
        el("li", SHARED_ID_WORDS.format(event_id=c))
        if c in context.shared
        else el("li", *result_lines(context, c))
        for c in decision.cites
    ]
    return el(
        "div",
        el("p", GROUNDS_WORDS.format(word="と".join(words)), class_="meta"),
        el("ul", join(rows)),
        class_="grounds",
    )
