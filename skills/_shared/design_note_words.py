"""The words the analyst reads for a design's form, intent, status and events (ADR-0051).

Split out of ``design_note`` (#295): the note, the report and the question tree
take these words from here, so no two of them word a design differently. It also
holds how they read a field of a design as written (``statement_of``,
``step_text``), so no two of them read it differently.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from insight_blueprint.models.design import (
    AnalysisDesign,
    AnalysisIntent,
    DesignForm,
    DesignStatus,
)


@dataclass(frozen=True)
class FormWords:
    """The words the reader sees for one form of design (ADR-0051).

    The note, the report and the question tree take them from here, so no two of
    them word a form differently.
    """

    statement: str  # what the design's first field is called
    background: str
    # (direction, heading) of each evidence group; () for a form that is not judged
    directed: tuple[tuple[str, str], ...]
    lead_sentences: Mapping[DesignStatus, str]  # one for each conclusion of the form


def _verdict_words(statement: str) -> FormWords:
    return FormWords(
        statement=statement,
        background="背景",
        directed=(
            ("supports", f"{statement}を支持する証拠"),
            ("contradicts", f"{statement}に反する証拠"),
        ),
        lead_sentences={
            DesignStatus.supported: f"{statement}は支持された。",
            DesignStatus.rejected: f"{statement}は棄却された。",
            DesignStatus.inconclusive: (
                f"{statement}を支持するとも棄却するとも結論できなかった。"
            ),
        },
    )


FORM_WORDS: Mapping[DesignForm, FormWords] = {
    DesignForm.exploration: FormWords(
        statement="探索の問い",
        background="背景",
        directed=(),
        lead_sentences={DesignStatus.explored: "探索を終えた。判定はしていない。"},
    ),
    DesignForm.confirmation: _verdict_words("検証仮説"),
    # A legacy exploration keeps the words it was written with (ADR-0049).
    DesignForm.legacy_exploration: _verdict_words("仮説"),
}

LEGACY_NOTE = "旧形式の探索: 探索の分析設計に、仮説と判定が書かれている。"

# The intent as the reader sees it, one word for each (intent, form) a design can
# hold; a saved mixed design reads as a confirmation (ADR-0049, ADR-0051).
_INTENT_WORDS: Mapping[tuple[AnalysisIntent, DesignForm], str] = {
    (AnalysisIntent.exploratory, DesignForm.exploration): "探索",
    (AnalysisIntent.confirmatory, DesignForm.confirmation): "検証",
    (AnalysisIntent.mixed, DesignForm.confirmation): "探索と検証（旧形式）",
    (AnalysisIntent.exploratory, DesignForm.legacy_exploration): "探索（旧形式）",
}

# The words of a status that are the same for every form (ADR-0051).
_STATUS_WORDS = {
    DesignStatus.in_review: "レビュー中",
    DesignStatus.revision_requested: "修正待ち",
    DesignStatus.analyzing: "分析中",
    DesignStatus.explored: "探索済み（判定はしない）",
}
_VERDICT_WORDS = {
    DesignStatus.supported: "支持",
    DesignStatus.rejected: "棄却",
    DesignStatus.inconclusive: "結論できず",
}


def intent_word(design: AnalysisDesign) -> str:
    """The intent as the reader sees it: one of four words (ADR-0051)."""
    return _INTENT_WORDS[design.analysis_intent, design.form()]


def intent_words_of(form: DesignForm) -> tuple[str, ...]:
    """Every intent word a design of *form* may be shown with; the first is its own."""
    return tuple(word for (_, f), word in _INTENT_WORDS.items() if f is form)


def direction_gloss(form: DesignForm, direction: str) -> str | None:
    """What a cited event's direction means for its design (ADR-0051).

    None when the form holds no hypothesis to lean on, or the direction is unknown.
    """
    headings = dict(FORM_WORDS[form].directed)
    if direction not in headings:
        return None
    return headings[direction].removesuffix("証拠")


def against_heading(form: DesignForm) -> str:
    """The heading of the evidence against the hypothesis of a judged *form*."""
    return dict(FORM_WORDS[form].directed)["contradicts"]


def status_word(form: DesignForm, status: DesignStatus) -> str:
    """The status as the reader sees it, worded by its role (ADR-0051)."""
    if status in _STATUS_WORDS:
        return _STATUS_WORDS[status]
    return f"{FORM_WORDS[form].statement}の判定: {_VERDICT_WORDS[status]}"


def verdict_word(status: DesignStatus) -> str | None:
    """The verdict alone, in the word the note uses; None while there is none."""
    return _VERDICT_WORDS.get(status)


def lead_sentence(form: DesignForm, status: DesignStatus) -> str | None:
    """The fixed sentence a conclusion opens with; None before the design concludes.

    The note's conclusion and the report both take it from here.
    """
    return FORM_WORDS[form].lead_sentences.get(status)


def statement_of(design: AnalysisDesign) -> tuple[str, str]:
    """(statement, background) as the design holds them: its question or its hypothesis."""
    if not design.form().judges:
        return design.exploration_question or "", design.exploration_background or ""
    return design.hypothesis_statement or "", design.hypothesis_background or ""


def step_text(step: object) -> str:
    """A step of ``methodology.steps`` as written: its description, or itself.

    ``/analysis-design`` writes a step as ``{"description": ...}`` (#296). This
    reads one step; how the whole ``steps`` field is read (a list, one text,
    empty) is still each caller's.
    """
    if isinstance(step, dict):
        description = cast("dict[str, object]", step).get("description")
        if isinstance(description, str):
            return description
    return str(step)


def opening_heading(form: DesignForm) -> str:
    words = FORM_WORDS[form]
    return f"{words.statement}と{words.background}"


# The kinds of journal event (docs/UBIQUITOUS_LANGUAGE.md).
EVENT_WORDS = {
    "observe": "観察",
    "hypothesize": "仮説",
    "evidence": "証拠",
    "hearing": "人に聞いた答え",
    "question": "問い",
    "decide": "決定",
    "reflect": "振り返り",
    "conclude": "結論",
    "branch": "派生",
}
