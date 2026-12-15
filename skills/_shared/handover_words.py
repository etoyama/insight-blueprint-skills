"""The words of the rows of the check before a hand-over (ADR-0063).

The page, ``tree_io handover`` and the precheck on the check (``precheck_words``)
name a row in these words, so the chat sums up a row as the page shows it.
A leaf below ``tree_words`` and ``precheck_words``, which both read it.
"""

from __future__ import annotations

from insight_blueprint.models.check import CheckSubject
from skills._shared.declared_words import DECLARED_LABEL, NOT_WRITTEN
from skills._shared.design_note import (
    FIGURES_HEADING,
    INTENT_LABEL,
    SCOPE_WORDS,
    SECTION_WORDS,
)
from skills._shared.design_note_check import CHECK_SUBJECT_WORDS
from skills._shared.handover import HandoverRow

# A row the analysis note also names is named as the note names it.
HANDOVER_ROW_WORDS = {
    HandoverRow.intent: INTENT_LABEL,
    HandoverRow.statement: "何に答えるか",
    HandoverRow.criterion: CHECK_SUBJECT_WORDS[CheckSubject.criterion],
    HandoverRow.population: SCOPE_WORDS["population"],
    HandoverRow.grain: SCOPE_WORDS["grain"],
    HandoverRow.denominator: SCOPE_WORDS["denominator"],
    HandoverRow.declared: DECLARED_LABEL,
    HandoverRow.sources: SECTION_WORDS["sources"],
    HandoverRow.method: SECTION_WORDS["method"],
    HandoverRow.metric: "主指標",
    HandoverRow.extraction: CHECK_SUBJECT_WORDS[CheckSubject.extraction],
    HandoverRow.chart: FIGURES_HEADING,
}

__all__ = ["HANDOVER_ROW_WORDS", "NOT_WRITTEN"]
