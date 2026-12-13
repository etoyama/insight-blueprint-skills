"""The words every reader says of a delegated judgment (Epic 39, ADR-0086, ADR-0087).

A journal event, a statement of an answer and a tree decision that hold the mark
``delegated`` were decided by the dialogue agent the analyst delegated to. The
tree page, the analysis note, the report and the chat say so in these words, and
only from the mark: no reader works out who decided from anything else.

This module is a leaf that every rendering module reads: the tree page, the
analysis note, the report, the strength screen and the chat. It also holds
where a mark is said (``first_said``): a renderer does not decide that itself.
What a judgment decided is said by ``tree_words.judgment_rows``, which knows how
the analyst counts a round; the rows it gives are rendered here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple, Protocol

from insight_blueprint.models.delegation import DelegatedGate, DelegatedJudgment
from insight_blueprint.models.tree import AnswerStatement
from skills._shared._html import Html, el, join, table

DELEGATED_WORD = "任されて決めた"
DELEGATED_MARK = f"（{DELEGATED_WORD}）"

JUDGMENTS_HEADING = "任されて決めたこと"
# The tree page's section of the judgments, which every note of it links to.
JUDGMENTS_ANCHOR = "judgments"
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
# On return the analyst reads first what a check held back (US-5 AC 3, AC 4).
CHECK_HEADER = "確かめ"
NOTHING_FOUND = "見つからなかった"
NOT_PASSED = "（通らなかった）"
READ_FIRST_LEAD = (
    "データに合わせて範囲を直して任せた分析設計の判断を最初に並べ、直す前と後を出す。"
    "次に、確かめが通らなかった判断と、理由が残っていない判断を並べ、その後に任されて任せた分析設計を並べる。"
    "任されて任せた分析設計は、確かめが通っていても、分母と粒度を分析者がまだ読んでいないので先に並べる。"
    "通らなかった判断も、後の判断で同じ対象の確かめが通ったものはたたむ。"
)
NONE_HELD = "確かめが通らなかった判断も、任されて任せた分析設計も無い。"
FOLDED_SUMMARY = "確かめが通った判断と、確かめの無い判断（{count} 件）"
# A mark whose judgment the record does not hold: someone removed it by hand.
NOT_IN_RECORD = "この判断の理由は残っていない"
_DASH = "—"


def delegated_mark(judgment_id: str | None) -> str:
    """The mark after a record; empty for one the analyst decided."""
    return DELEGATED_MARK if judgment_id else ""


class _Record(Protocol):
    """A journal event, or any record but a statement, that may hold the mark."""

    @property
    def delegated(self) -> str | None: ...


def first_said(record: AnswerStatement | _Record) -> str:
    """The mark after *record* where a reader says it first; empty elsewhere.

    Only the place where the record first appears calls this, so a section that
    repeats it holds no mark (the human chose it on the sample). On a statement
    the mark follows the strength only: it says the agent chose how far to say
    it, which a statement without one never was.
    """
    if isinstance(record, AnswerStatement) and record.strength is None:
        return ""
    return delegated_mark(record.delegated)


class ScopeChangeRow(NamedTuple):
    """One fix that moved the scope of a design a judgment took, as the check says it."""

    target: str
    label: str
    before: tuple[str, ...]
    after: tuple[str, ...]


class ScopeChangeTable(NamedTuple):
    """The fixes of the designs a judgment took narrowed, under their heads.

    The heads are those of the check before a hand-over, which ``tree_words``
    holds: this leaf keeps no copy of them.
    """

    heads: tuple[str, ...]
    rows: tuple[ScopeChangeRow, ...]


@dataclass(frozen=True)
class JudgmentRow:
    """One judgment as a reader lists it; ``judgment`` is None when the record lacks it."""

    id: str
    what: str  # what it decided, in the analyst's words (tree_words.judgment_rows)
    judgment: DelegatedJudgment | None
    # What each check of it found, in the analyst's words (tree_words.judgment_rows).
    checks: tuple[str, ...] = ()
    # A check of it failed and no later judgment settled it (Delegation.still_held).
    held: bool = False
    # The fixes that moved the scope of its targets (tree_words.judgment_rows).
    scope_changes: ScopeChangeTable | None = None
    # It handed over a design whose scope a fix moved: its review passed (ADR-0095 6).
    narrowed_handed_over: bool = False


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


def _held(row: JudgmentRow) -> bool:
    # A mark the record lost was never checked, so nothing says it passed.
    return row.judgment is None or row.held


def read_first(row: JudgmentRow) -> bool:
    """Whether the analyst reads *row* before the fold on return (US-5 AC 3, AC 4).

    A check that failed and was not settled later holds it there, and so does
    a hand-over: the analyst has not read the denominator or the grain of what
    was handed over. Every other judgment is folded.
    """
    return _held(row) or (
        row.judgment is not None and row.judgment.gate is DelegatedGate.handover_check
    )


def _check_cell(row: JudgmentRow) -> Html | str:
    if not row.checks:
        return _DASH
    return el("ul", *(el("li", line) for line in row.checks))


def _lines(lines: tuple[str, ...]) -> Html | str:
    if len(lines) == 1:
        return lines[0]
    return el("ul", *(el("li", line) for line in lines))


def _what_cell(row: JudgmentRow) -> Html | str:
    """What *row* decided, and under it the fixes of the designs it took narrowed."""
    if row.scope_changes is None:
        return row.what
    fixes = table(
        row.scope_changes.heads,
        (
            (c.target, c.label, _lines(c.before), _lines(c.after))
            for c in row.scope_changes.rows
        ),
    )
    return join([el("p", row.what), fixes])


def _rows_table(rows: Sequence[JudgmentRow]) -> Html:
    return table(
        (*JUDGMENT_HEADERS, CHECK_HEADER),
        (
            (cells[0], _what_cell(r), *cells[2:], _check_cell(r))
            for r in rows
            for cells in [row_cells(r)]
        ),
    )


def judgments_html(rows: Sequence[JudgmentRow]) -> Html | None:
    """The section that lists *rows*; none when nothing was decided when delegated.

    What the analyst reads first comes before the fold, in the order written;
    the rest is folded (``read_first``).
    """
    if not rows:
        return None
    # A narrowed design handed over first: its analysis runs on a scope the
    # analyst did not read. Then what a check held back, then the hand-overs
    # that passed.
    narrowed = [r for r in rows if r.narrowed_handed_over]
    held = [r for r in rows if _held(r) and r not in narrowed]
    first = [
        *narrowed,
        *held,
        *(r for r in rows if read_first(r) and r not in narrowed and r not in held),
    ]
    folded = [r for r in rows if not read_first(r)]
    return el(
        "section",
        el("h2", JUDGMENTS_HEADING),
        el("p", JUDGMENTS_LEAD),
        el("p", READ_FIRST_LEAD),
        _rows_table(first) if first else el("p", NONE_HELD),
        el(
            "details",
            el("summary", FOLDED_SUMMARY.format(count=len(folded))),
            _rows_table(folded),
        )
        if folded
        else None,
        id=JUDGMENTS_ANCHOR,
    )
