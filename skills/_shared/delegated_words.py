"""The words every reader says of a delegated judgment (Epic 39, ADR-0086, ADR-0087).

A journal event, a statement of an answer and a tree decision that hold the mark
``delegated`` were decided by the dialogue agent the analyst delegated to. The
tree page, the analysis note, the report and the chat say so in these words, and
only from the mark: no reader works out who decided from anything else.

This module is a leaf: ``design_note`` and ``tree_words`` both read it. What a
judgment decided is said by ``tree_words.judgment_rows``, which knows how the
analyst counts a round; the rows it gives are rendered here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from insight_blueprint.models.delegation import DelegatedJudgment
from skills._shared._html import Html, el, table

DELEGATED_WORD = "任されて決めた"
DELEGATED_MARK = f"（{DELEGATED_WORD}）"

JUDGMENTS_HEADING = "任されて決めたこと"
JUDGMENTS_LEAD = (
    f"「{DELEGATED_MARK}」は、分析者が判断を任せていた間に、エージェントが分析者の代わりに"
    "決めたことに付ける。答えの文の「（言える）」「（示唆まで）」に続くときは、どこまで言い切るかも"
    "分析者でなくエージェントが選んだ。印は、記録が最初に出る所と、どこまで言い切るかを選ぶ画面に付け、"
    "同じ文を繰り返す欄には付けない。"
    "判断ごとに、何を決めたか、課題、比べた案、決め手を並べる。"
)
# The report goes to the customer: its body holds no mark, only the appendix does.
REPORT_JUDGMENTS_LEAD = (
    "分析者が判断を任せていた間に、エージェントが分析者の代わりに決めたことを、判断ごとに並べる。"
    f"上の表で「{DELEGATED_MARK}」を付けた記録は、ここに並べた判断のどれかで決めた。"
)
# Where a note of the tree page would list its judgments: the page lists them once.
NOTE_JUDGMENTS_POINTER = (
    f"この分析で任されて決めたことは、ページの「{JUDGMENTS_HEADING}」にある。"
)
JUDGMENT_HEADERS = ("判断", "何を決めたか", "課題", "比べた案", "決め手")
# A mark whose judgment the record does not hold: someone removed it by hand.
NOT_IN_RECORD = "この判断の理由は残っていない"
_DASH = "—"


def delegated_mark(judgment_id: str | None) -> str:
    """The mark after a record; empty for one the analyst decided."""
    return DELEGATED_MARK if judgment_id else ""


@dataclass(frozen=True)
class JudgmentRow:
    """One judgment as a reader lists it; ``judgment`` is None when the record lacks it."""

    id: str
    what: str  # what it decided, in the analyst's words (tree_words.judgment_rows)
    judgment: DelegatedJudgment | None


def row_cells(row: JudgmentRow) -> tuple[str, str, str, str, str]:
    """The cells of *row* under ``JUDGMENT_HEADERS``, as plain text."""
    judgment = row.judgment
    if judgment is None:
        return (row.id, row.what, _DASH, _DASH, _DASH)
    reason = judgment.reason
    return (
        row.id,
        row.what,
        reason.problem,
        "／".join(reason.options),
        reason.deciding_criterion,
    )


def judgments_html(
    rows: Sequence[JudgmentRow], *, id_: str, heading: str = "h2"
) -> Html | None:
    """The section that lists *rows*; none when nothing was decided when delegated.

    *heading* is the tag of its heading: a note inside the tree page heads its
    sections one level below the page's.
    """
    if not rows:
        return None
    return el(
        "section",
        el(heading, JUDGMENTS_HEADING),
        el("p", JUDGMENTS_LEAD),
        table(JUDGMENT_HEADERS, (row_cells(r) for r in rows)),
        id=id_,
    )
