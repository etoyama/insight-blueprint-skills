"""Where each analysis of a tree page stands: its stage, and what waits for the analyst.

Pure, like ``tree_render``: every string is untrusted and goes through
``_html``. The words come from ``tree_words``; the stage from
``AnalysisStage`` (ADR-0061 6), never from the status alone.
"""

from __future__ import annotations

from insight_blueprint.models.analysis_stage import AnalysisStage
from skills._shared._html import Html, el, join
from skills._shared.delegated_words import delegated_mark
from skills._shared.design_note import note_anchor
from skills._shared.design_note_check import (
    check_anchor,
    check_summary,
    difference_lines,
)
from skills._shared.design_note_words import status_word
from skills._shared.tree_render_parts import (
    Context,
    DesignSummary,
    id_key,
    join_links,
    link_to,
)
from skills._shared.tree_words import (
    ASKS_LEAD,
    CHECK_OPEN,
    LINKED_NODES,
    NOT_USED_REASON,
    STAGE_WORDS,
    STAGES_WITH_STATUS,
    STOP_REASON,
    WHAT_IS_ASKED,
    asks_heading,
)

# Not used yet has a result on record, like one waiting for its reflection: the
# same colour, and a dotted frame to tell them apart without it.
# Stopped is grey, near the grey of not started, so it also has a shape: a
# dashed frame on its question and stripes on its stage (the analyst read the real page).
STAGE_CSS = """.progress-stopped { border-left-color: var(--stopped); border-left-style: dashed; }
.stage {
  font-weight: 700; border: 1px solid; border-radius: 3px; padding: 0 .4em;
  white-space: nowrap;
}
.stage-before_run { color: var(--muted); border-style: dashed; }
.stage-running { color: var(--accent); }
.stage-awaiting_confirmation { color: var(--awaiting-confirmation); }
.stage-stopped {
  color: var(--stopped);
  background: repeating-linear-gradient(
    -45deg, transparent 0 4px, color-mix(in srgb, currentColor 22%, transparent) 4px 6px
  );
}
.stage-not_used_yet { color: var(--awaiting-reflection); border-style: dotted; }
.stage-awaiting_reflection { color: var(--awaiting-reflection); }
.stage-finished { color: var(--analyzed); }
.asks {
  border: 2px solid var(--awaiting-confirmation); padding: .2rem 1rem .6rem;
  margin: 1rem 0;
}
.asks h2 { margin-top: .6rem; }
.differences { margin: .2rem 0; padding-left: 1.2rem; }
"""


def stage_parts(design: DesignSummary) -> list[Html | str]:
    """The stage word, and the status word where it adds to the stage.

    A design keeps its status while it waits, stops or has its results, so a
    status word there would read against the stage.
    """
    parts: list[Html | str] = [
        el(
            "span",
            STAGE_WORDS[design.stage][0],
            class_=f"stage stage-{design.stage.value}",
        )
    ]
    if design.stage in STAGES_WITH_STATUS:
        parts.append(f"　{status_word(design.form, design.status)}")
    return parts


def stage_notes(design: DesignSummary) -> list[Html]:
    """What a design waiting for the analyst asks, or why it was stopped or set aside."""
    notes = [el("p", f"{WHAT_IS_ASKED}: {ask}") for ask in design.asks]
    if design.stop_reason is not None:
        notes.append(el("p", f"{STOP_REASON}: {design.stop_reason}"))
    if design.not_used_reason is not None:
        said = f"{design.not_used_reason}{delegated_mark(design.not_used_delegated)}"
        notes.append(el("p", f"{NOT_USED_REASON}: {said}"))
    return notes


def check_lines(design: DesignSummary) -> list[Html]:
    """How the check of a design stands, and each difference it found (ADR-0070).

    Nothing before the notebook ran: there is no computation to check.
    """
    said = check_summary(design.check)
    if said is None:
        return []
    # A check not done has no result to open.
    opened = (
        ["　", link_to(check_anchor(note_anchor(design.id)), CHECK_OPEN)]
        if design.check.checked
        else []
    )
    differences = difference_lines(design.check)
    return [
        el("p", said, *opened, class_="check"),
        *([el("ul", *differences, class_="differences")] if differences else []),
    ]


def _ask_item(context: Context, design: DesignSummary) -> Html:
    nodes = context.linked_by.get(design.id, [])
    head = el(
        "p",
        el("strong", link_to(f"design-{design.id}", design.id)),
        f" {design.title}",
    )
    linked = (
        el("p", f"{LINKED_NODES}: ", *join_links(nodes), class_="meta")
        if nodes
        else None
    )
    return el("li", join([head, linked, *stage_notes(design)]))


def asks_section(context: Context) -> Html | None:
    """The analyses that wait for the analyst, ahead of the answer; none, no section."""
    waiting = [
        d
        for d in sorted(context.designs.values(), key=lambda d: id_key(d.id))
        if d.stage is AnalysisStage.awaiting_confirmation
    ]
    if not waiting:
        return None
    items = join(_ask_item(context, d) for d in waiting)
    return el(
        "section",
        join(
            [
                el("h2", asks_heading(len(waiting))),
                el("p", ASKS_LEAD),
                el("ul", items),
            ]
        ),
        class_="asks",
        id="asks",
    )
