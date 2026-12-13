"""The check before a hand-over on a tree page: the designs side by side (ADR-0063).

Pure, like ``tree_render``: every string is untrusted and goes through
``_html``. Which designs are read is chosen by the caller with
``handover.to_hand_over``, which rows differ by ``handover.differing_rows``;
the words come from ``tree_words``.
"""

from __future__ import annotations

from collections.abc import Sequence

from insight_blueprint.models.precheck import FieldChange, SelfCheckItem, SourceProbe
from skills._shared._html import Html, el, join
from skills._shared.handover import (
    Absent,
    ChartPlan,
    HandoverDesign,
    HandoverRow,
    differing_rows,
)
from skills._shared.handover_words import (
    HANDOVER_ROW_WORDS,
)
from skills._shared.precheck_words import (
    ASK_ANALYST_LEAD,
    ASK_WHY_WORDS,
    CHANGES_CAPTION,
    CHANGES_HEADS,
    LENS_WORDS,
    PRECHECK_LEAD,
    PRECHECK_STATE_WORDS,
    PRECHECK_WAITING,
    PROBE_COLUMN_HEADS,
    PROBE_ROW,
    RESULT_WORDS,
    SCOPE_CHANGED_MARK,
    SELF_CHECK_ROW,
    UPLOAD_PROBE_NOTE,
    change_label,
    change_texts,
    columns_summary,
    not_probed_text,
    profile_cells,
    rows_text,
)
from skills._shared.tree_render_parts import Context, join_links, link_to
from skills._shared.tree_words import (
    ABSENT_WORDS,
    COMMENT_WORD,
    DIFFERS_WORD,
    GATHER_BUTTON,
    GATHERED_HEAD,
    GATHERED_NOTE,
    HANDOVER_LEAD,
    LINKED_NODES,
    NO_COMMENT,
    chart_text,
    handover_heading,
)

HANDOVER_CSS = """.handover {
  border: 2px solid var(--accent); padding: .2rem 1rem .6rem; margin: 1rem 0;
}
.handover h2 { margin-top: .6rem; }
.handover .scroll { overflow-x: auto; }
.handover table { border-collapse: collapse; width: 100%; }
.handover th, .handover td {
  border: 1px solid var(--line); padding: .3rem .5rem; text-align: left;
  vertical-align: top; overflow-wrap: anywhere;
}
.handover thead th { min-width: 16rem; }
.handover thead .meta { display: block; font-weight: 400; }
.handover tbody th { width: 7.5em; white-space: nowrap; }
.handover tr.differs th { border-left: 4px solid var(--investigating); }
.handover .differs-word {
  display: block; color: var(--investigating); font-weight: 700; font-size: .85rem;
}
.handover pre {
  margin: 0 0 .3rem; white-space: pre-wrap; overflow-wrap: break-word;
  background: var(--bg); padding: .3rem .4rem; font-size: .85rem;
}
.handover ul { margin: 0; padding-left: 1.1rem; }
.handover textarea { width: 100%; box-sizing: border-box; min-height: 4.5em; font: inherit; }
.handover button { font: inherit; margin: .6rem 0 .3rem; padding: .2rem .8rem; }
.handover .scope-changed {
  display: inline-block; color: var(--awaiting-confirmation);
  border: 1px solid var(--awaiting-confirmation); font-size: .85rem;
  font-weight: 700; padding: 0 .4rem;
}
.handover details { margin: .2rem 0 .4rem; }
.handover table.probe, .handover table.changes { font-size: .85rem; width: auto; }
.handover table.probe th, .handover table.changes th { white-space: nowrap; }
.handover ul.self-check { list-style: none; padding-left: 0; }
.handover ul.self-check li { margin-bottom: .35rem; }
.handover .result { font-size: .85rem; font-weight: 700; margin-left: .3rem; }
.handover .why { margin: .2rem 0; }
"""

# Gathers the comment of each design after its id into the read-only box. It
# reads the page and writes the page: nothing leaves it (ADR-0063 7). The words
# are the box's data attributes, so the script holds none.
HANDOVER_SCRIPT = """(function () {
  var button = document.getElementById("handover-gather");
  var out = document.getElementById("handover-gathered");
  if (!button || !out) { return; }
  button.addEventListener("click", function () {
    var lines = [];
    document.querySelectorAll("textarea[data-design-id]").forEach(function (box) {
      var text = box.value.trim();
      if (text) { lines.push(box.dataset.designId + ": " + text); }
    });
    out.value = lines.length ? out.dataset.head + "\\n" + lines.join("\\n") : out.dataset.none;
    out.hidden = false;
    out.focus();
    out.select();
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(out.value).catch(function () {});
    }
  });
})();
"""


def _value(design: HandoverDesign, row: HandoverRow) -> Html:
    value = design.values[row]
    if isinstance(value, Absent):
        return el("td", ABSENT_WORDS[value])
    if isinstance(value, str):
        return el("td", value)
    if row is HandoverRow.extraction:
        # In full, each step as written: the analyst reads the query itself.
        return el("td", join(el("pre", str(step)) for step in value))
    lines = (chart_text(v) if isinstance(v, ChartPlan) else v for v in value)
    return el("td", el("ul", join(el("li", line) for line in lines)))


def _row(designs: Sequence[HandoverDesign], row: HandoverRow, differs: bool) -> Html:
    head = el(
        "th",
        HANDOVER_ROW_WORDS[row],
        el("span", DIFFERS_WORD, class_="differs-word") if differs else None,
        scope="row",
    )
    return el(
        "tr",
        head,
        *(_value(d, row) for d in designs),
        class_="differs" if differs else None,
        data_row=row.value,
    )


def _small_table(class_: str, heads: tuple[str, ...], rows: list[Html]) -> Html:
    return el(
        "div",
        el(
            "table",
            el("thead", el("tr", *(el("th", h) for h in heads))),
            el("tbody", join(rows)),
            class_=class_,
        ),
        class_="scroll",
    )


def _source(source: SourceProbe, *, upload: bool) -> Html:
    name = el("strong", source.source_id)
    if source.not_probed is not None:
        return el("p", name, f": {not_probed_text(source.not_probed)}")
    columns = source.columns or []
    rows = el("p", name, f": {rows_text(source.rows or 0)}")
    # The page /tree-upload sends leaves the repository: the values of a column
    # (its range, the values it lists) stay on the page at hand.
    if upload:
        return join([rows, el("p", UPLOAD_PROBE_NOTE, class_="meta")])
    return join(
        [
            rows,
            el(
                "details",
                el("summary", columns_summary(len(columns))),
                _small_table(
                    "probe",
                    PROBE_COLUMN_HEADS,
                    [
                        el("tr", *(el("td", cell) for cell in profile_cells(c)))
                        for c in columns
                    ],
                ),
            ),
        ]
    )


def _side(field: str, lines: tuple[str, ...]) -> Html:
    # The query is read as written, as in the extraction row.
    if field == "methodology.steps":
        return el("td", join(el("pre", line) for line in lines))
    if len(lines) == 1:
        return el("td", lines[0])
    return el("td", el("ul", join(el("li", line) for line in lines)))


def _changes(changes: list[FieldChange]) -> Html:
    rows = []
    for change in changes:
        before, after = change_texts(change)
        rows.append(
            el(
                "tr",
                el("td", change_label(change.field)),
                _side(change.field, before),
                _side(change.field, after),
            )
        )
    return join(
        [
            el("p", CHANGES_CAPTION, class_="meta"),
            _small_table("changes", CHANGES_HEADS, rows),
        ]
    )


def _lens(item: SelfCheckItem) -> Html:
    return el(
        "li",
        el("span", LENS_WORDS[item.lens], class_="lens"),
        " ",
        el("span", RESULT_WORDS[item.result], class_="result"),
        el("p", item.note, class_="why") if item.note else None,
        _changes(item.changes) if item.changes else None,
    )


def _probe_cell(design: HandoverDesign, *, upload: bool) -> Html:
    if not design.precheck_done:
        return el("td", PRECHECK_STATE_WORDS[design.precheck.state])
    return el("td", join(_source(s, upload=upload) for s in design.probed))


def _self_check_cell(design: HandoverDesign) -> Html:
    done = design.precheck.done
    if done is None:
        return el("td", PRECHECK_STATE_WORDS[design.precheck.state])
    return el(
        "td",
        el("ul", join(_lens(i) for i in done.self_check.items), class_="self-check"),
    )


def _precheck_rows(designs: Sequence[HandoverDesign], *, upload: bool) -> Html:
    """The two rows of the precheck: what the probe read and how the design was read again."""
    return join(
        [
            el(
                "tr",
                el("th", PROBE_ROW, scope="row"),
                *(_probe_cell(d, upload=upload) for d in designs),
                data_row="probe",
            ),
            el(
                "tr",
                el("th", SELF_CHECK_ROW, scope="row"),
                *(_self_check_cell(d) for d in designs),
                data_row="self_check",
            ),
        ]
    )


def _column_head(context: Context, design: HandoverDesign) -> Html:
    nodes = context.linked_by.get(design.id, [])
    return el(
        "th",
        el("strong", link_to(f"design-{design.id}", design.id)),
        " ",
        el("span", SCOPE_CHANGED_MARK, class_="scope-changed")
        if design.scope_changes
        else None,
        f" {design.title} ",
        el("span", f"{LINKED_NODES}: ", *join_links(nodes), class_="meta")
        if nodes
        else None,
        scope="col",
    )


def _comment_row(designs: Sequence[HandoverDesign]) -> Html:
    return el(
        "tr",
        el("th", COMMENT_WORD, scope="row"),
        *(
            el(
                "td",
                el(
                    "textarea",
                    "",
                    data_design_id=d.id,
                    aria_label=f"{d.id} {COMMENT_WORD}",
                ),
            )
            for d in designs
        ),
        data_row="comment",
    )


def _ask_analyst(designs: Sequence[HandoverDesign]) -> Html | None:
    """The designs the analyst is asked about though the check is delegated, with why.

    Read from ``HandoverDesign.ask``, as ``ask_analyst`` of ``tree_io handover`` is.
    """
    asked = [d for d in designs if d.ask]
    if not asked:
        return None
    return el(
        "div",
        el("p", ASK_ANALYST_LEAD),
        el(
            "ul",
            join(
                el("li", f"{d.id}: {''.join(ASK_WHY_WORDS[why] for why in d.ask)}")
                for d in asked
            ),
        ),
        class_="ask-analyst notice",
    )


def handover_section(
    context: Context, designs: Sequence[HandoverDesign], *, upload: bool = False
) -> Html | None:
    """*designs*, chosen by ``handover.to_hand_over``, side by side; none, no section.

    With *upload*, the page ``/tree-upload`` sends: no value of a column the probe
    read, and no notice that waits for or asks the analyst.
    """
    if not designs:
        return None
    differs = set(differing_rows(designs))
    table = el(
        "table",
        el(
            "thead",
            el("tr", el("td", ""), *(_column_head(context, d) for d in designs)),
        ),
        el(
            "tbody",
            join(_row(designs, row, row in differs) for row in HandoverRow),
            _precheck_rows(designs, upload=upload),
            _comment_row(designs),
        ),
    )
    return el(
        "section",
        join(
            [
                el("h2", handover_heading(len(designs))),
                el("p", HANDOVER_LEAD),
                el("p", PRECHECK_LEAD),
                # Its words come from the readings, which the driver reads too
                # (precheck_not_done), so the page and the chat do not disagree.
                # The page to upload asks a client nothing (ADR-0081 7).
                el("p", PRECHECK_WAITING, class_="notice")
                if not upload and not all(d.precheck_done for d in designs)
                else None,
                None if upload else _ask_analyst(designs),
                el("div", table, class_="scroll"),
                el("button", GATHER_BUTTON, type="button", id="handover-gather"),
                el(
                    "textarea",
                    "",
                    id="handover-gathered",
                    readonly="",
                    hidden="",
                    aria_label=GATHERED_HEAD,
                    data_head=GATHERED_HEAD,
                    data_none=NO_COMMENT,
                ),
                el("p", GATHERED_NOTE, class_="note"),
            ]
        ),
        class_="handover",
        id="handover",
    )
