"""The strength screen said in the chat (Epic 38 US-5, ADR-0072).

Pure, like ``tree_render_strength``: the page and the chat are both laid out
from one ``StrengthScreen``, and every sentence comes from ``strength_screen``.
This module only orders those sentences as lines. The page's buttons become
the lines of the reply, and the proposal from the records is said only by
``said_after``, once the analyst has chosen (ADR-0078 2).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from insight_blueprint.models.proposal import StrengthChoice
from skills._shared.strength_screen import (
    ASK_STRENGTH,
    BELOW_NOTE,
    CHANGE_WORDS,
    CHOICES_MEAN,
    LAID_OUT,
    NEED_STRENGTH,
    NEED_WHY,
    ONCE_CHOSEN,
    ONCE_REPLIED,
    ONCE_REPLIED_BELOW_ONLY,
    REPLY_HEAD,
    REPLY_REVIEW,
    REPLY_SET_ASIDE,
    REPLY_VIEW,
    REVIEW_HELD,
    REVIEW_WHAT,
    REVIEW_WHY,
    TO_WRITE,
    TO_WRITE_BELOW_ONLY,
    VIEW_LABEL,
    VIEW_NOTE,
    WRITTEN_HEAD,
    AnalysisShown,
    ChangedBelow,
    FigureShown,
    SentenceShown,
    StrengthScreen,
    below_only_line,
    below_only_summary,
    below_summary,
    capped_line,
    change_line,
    chose_line,
    figure_ask,
    figure_line,
    gathered_head,
    heading,
    lead,
    left_out_line,
    other_metrics_line,
    proposed_line,
    records_summary,
    reply_choice_line,
    reply_review_line,
    reply_set_aside_line,
    reply_view_line,
    result_line,
    set_aside_note,
    source_line,
    statement_line,
    verdict_line,
)

_INDENT = "  "


@dataclass(frozen=True)
class FigureOnFile:
    design_id: str
    figure: FigureShown


def figures_of(screen: StrengthScreen) -> list[FigureOnFile]:
    """Every figure the chat names, once each, in the order it names them."""
    seen: dict[tuple[str, int], FigureOnFile] = {}
    for analysis in _analyses(screen):
        for figure in analysis.figures:
            seen.setdefault(
                (analysis.design_id, figure.number),
                FigureOnFile(analysis.design_id, figure),
            )
    return list(seen.values())


def _analyses(screen: StrengthScreen) -> Iterator[AnalysisShown]:
    """Every analysis the screen names: those of the sentences, then those only set aside."""
    for sentence in screen.sentences:
        yield from sentence.analyses
        for source in sentence.sources:
            yield from source.set_aside
    for below in screen.below_only:
        yield from below.set_aside


def said_before(screen: StrengthScreen) -> str:
    """What the chat says before the analyst chooses: the page, and the shape of the reply."""
    lines = [heading(screen), lead(screen)]
    if screen.sentences:
        lines += [LAID_OUT, CHOICES_MEAN, ONCE_CHOSEN]
    for sentence in screen.sentences:
        lines += ["", *_sentence(sentence)]
    if screen.below_only:
        lines += ["", below_only_summary(screen), BELOW_NOTE]
        for below in screen.below_only:
            lines += [below_only_line(below), *_changed(below.changes)]
    figures = figures_of(screen)
    if figures:
        first = figures[0]
        lines += ["", figure_ask(_shown(screen, first.design_id), first.figure)]
    lines += ["", VIEW_LABEL, VIEW_NOTE, "", *_reply_shape(screen)]
    return "\n".join(lines)


def _shown(screen: StrengthScreen, design_id: str) -> AnalysisShown:
    return next(a for a in _analyses(screen) if a.design_id == design_id)


def _sentence(sentence: SentenceShown) -> list[str]:
    lines = [
        source_line(sentence),
        f"{sentence.number}. {sentence.text}",
        change_line(sentence),
    ]
    for analysis in sentence.analyses:
        lines += [
            records_summary(analysis),
            *(f"{_INDENT}{record}" for record in analysis.records),
            *_results(analysis),
        ]
    lines += [capped_line(a) for a in sentence.capped_by()]
    for source in sentence.sources:
        if source.changes:
            lines += [below_summary(source), *_changed(source.changes), BELOW_NOTE]
    lines.append(ASK_STRENGTH)
    return lines


def _results(analysis: AnalysisShown) -> list[str]:
    return [
        *(result_line(analysis, result) for result in analysis.results),
        *([other_metrics_line(analysis)] if analysis.other_metrics else []),
        *(figure_line(figure) for figure in analysis.figures),
        *(
            [verdict_line(analysis)]
            if analysis.verdict and analysis.has_verdict
            else []
        ),
        *([REVIEW_WHY, REVIEW_WHAT] if analysis.review_advised else []),
    ]


def _changed(changes: tuple[ChangedBelow, ...]) -> list[str]:
    return [
        line
        for change in changes
        for line in (
            f"{_INDENT}{statement_line(change.statement)}"
            f"（{CHANGE_WORDS[change.change]}）",
            *(f"{_INDENT * 2}{left_out_line(why)}" for why in change.left_out),
        )
    ]


def _reply_shape(screen: StrengthScreen) -> list[str]:
    """The reply, line by line, in the shape the page gathers."""
    lines = [
        REPLY_HEAD,
        gathered_head(screen),
        *(reply_choice_line(sentence) for sentence in screen.sentences),
    ]
    aside = set_aside_ids(screen)
    if aside:
        lines += ["", REPLY_SET_ASIDE, *(reply_set_aside_line(d) for d in aside)]
    lines += ["", REPLY_VIEW, reply_view_line()]
    reviewed = review_ids(screen)
    if reviewed:
        lines += ["", REPLY_REVIEW, *(reply_review_line(d) for d in reviewed)]
    lines += ["", ONCE_REPLIED if screen.sentences else ONCE_REPLIED_BELOW_ONLY]
    return lines


def _once(analyses: list[AnalysisShown]) -> list[AnalysisShown]:
    return list({a.design_id: a for a in analyses}.values())


@dataclass(frozen=True)
class SaidAfter:
    text: str
    # The choices the page would gather: none for a sentence set aside. None
    # while a sentence lacks its choice or an analysis set aside its reason.
    choices: dict[int, StrengthChoice] | None


def set_aside_ids(screen: StrengthScreen) -> list[str]:
    """The analyses the page offers to set aside, once each, in the order it shows them."""
    return [
        a.design_id
        for a in _once([a for a in _analyses(screen) if a.set_aside_at is not None])
    ]


def review_ids(screen: StrengthScreen) -> list[str]:
    """The analyses the page offers a review for: those a sentence rests on."""
    return [
        a.design_id
        for a in _once(
            [a for s in screen.sentences for a in s.analyses if a.review_advised]
        )
    ]


def said_after(
    screen: StrengthScreen,
    choices: Mapping[int, StrengthChoice],
    set_aside: Mapping[str, str],
) -> SaidAfter:
    """What the chat says once the analyst has chosen: the proposal and what each choice writes.

    *choices* gives the choice of each sentence by its number; *set_aside*
    gives, by design id, why its result is not used yet. A choice for a
    sentence set aside is dropped, as the page drops it. What is missing is
    said with the words the page says it with.
    """
    numbers = {sentence.number for sentence in screen.sentences}
    for number in choices:
        if number not in numbers:
            raise ValueError(
                f"choices: sentence {number} is not one of the {len(numbers)}"
            )
    offered = set_aside_ids(screen)
    for design_id in set_aside:
        if design_id not in offered:
            raise ValueError(f"set_aside: {design_id} is not offered on this screen")
    lines: list[str] = []
    missing: list[str] = []
    kept: dict[int, StrengthChoice] = {}
    for sentence in screen.sentences:
        rests = {a.design_id for a in sentence.analyses}
        lines += ["", f"{sentence.number}. {sentence.text}"]
        if rests.intersection(set_aside):
            lines.append(set_aside_note(sentence))
            continue
        chosen = choices.get(sentence.number)
        if chosen is None:
            missing.append(f"{sentence.number} {NEED_STRENGTH}")
            continue
        if not sentence.can_choose(chosen):
            raise ValueError(
                f"choices: sentence {sentence.number} cannot be {chosen.value}"
            )
        kept[sentence.number] = chosen
        lines += [
            chose_line(chosen),
            proposed_line(sentence, chosen),
            WRITTEN_HEAD,
            *(f"{_INDENT}{statement_line(s)}" for s in sentence.variants[chosen]),
        ]
    missing += [
        f"{design_id} {NEED_WHY}"
        for design_id in offered
        if design_id in set_aside and not " ".join(set_aside[design_id].split())
    ]
    tail = (
        ["、".join(missing)]
        if missing
        else [TO_WRITE if screen.sentences else TO_WRITE_BELOW_ONLY]
    )
    return SaidAfter(
        "\n".join([*lines, "", *tail]).strip("\n"), None if missing else kept
    )


def said_for_review(screen: StrengthScreen, review: list[str]) -> str:
    """What the chat says of a reply that asks for a review first: it chooses nothing."""
    offered = review_ids(screen)
    for design_id in review:
        if design_id not in offered:
            raise ValueError(
                f"review: {design_id} is not offered a review on this screen"
            )
    return "\n".join([*(reply_review_line(d) for d in review), REVIEW_HELD])
