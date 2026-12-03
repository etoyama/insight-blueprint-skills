"""The strength screen said in the chat (Epic 38 US-5, ADR-0072).

Pure, like ``tree_render_strength``: the page and the chat are both laid out
from one ``StrengthScreen``, and every sentence comes from ``strength_screen``.
This module only orders those sentences as lines. The page's buttons become
the lines of the reply, and the proposal from the records is said only by
``said_after``, once the analyst has chosen (ADR-0078 2).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

from insight_blueprint.models.proposal import StrengthChoice
from skills._shared.strength_screen import (
    AnalysisShown,
    ChangedBelow,
    ConfirmedScreen,
    FigureShown,
    NextOption,
    SentenceShown,
    StrengthScreen,
)
from skills._shared.strength_words import (
    ASK_STRENGTH,
    BELOW_NOTE,
    CHANGE_WORDS,
    CHOICES_MEAN,
    CONFIRMED_HEAD,
    JOINED_HEAD,
    KEPT_NOTE,
    LAID_OUT,
    NEED_NEXT_WHY,
    NEED_ONE,
    NEED_STRENGTH,
    NEED_WHY,
    NEXT_LABEL,
    NEXT_NOTE,
    NEXT_WHY_LABEL,
    NOT_YET_HEAD,
    ONCE_CHOSEN,
    ONCE_REPLIED,
    ONCE_REPLIED_BELOW_ONLY,
    QUESTION_SET_ASIDE,
    QUESTIONS_HEAD,
    RAISED_KEPT,
    REMOVED_HEAD,
    REPLY_HEAD,
    REPLY_NEXT,
    REPLY_REMOVED,
    REPLY_REVIEW,
    REPLY_SET_ASIDE,
    REPLY_VIEW,
    REVIEW_HELD,
    REVIEW_WHAT,
    REVIEW_WHY,
    SPOKEN_ANSWER_HEAD,
    SPOKEN_HEAD,
    TO_WRITE,
    TO_WRITE_BELOW_ONLY,
    VIEW_LABEL,
    VIEW_NOTE,
    WEAKENED_HEAD,
    WRITTEN_HEAD,
    against_note,
    below_only_line,
    below_only_summary,
    below_summary,
    capped_line,
    change_line,
    changed_count_line,
    chose_line,
    figure_ask,
    figure_line,
    gathered_head,
    heading,
    how_to_find_out_line,
    kept_summary,
    lead,
    left_out_line,
    next_line,
    next_option_line,
    not_yet_line,
    other_metrics_line,
    proposed_line,
    question_unpicked,
    raised_line,
    records_summary,
    removed_line,
    reply_choice_line,
    reply_review_line,
    reply_set_aside_line,
    reply_view_line,
    result_line,
    said_less_answer,
    set_aside_note,
    shown_before_line,
    source_line,
    spoken_answer_lead,
    spoken_unpicked,
    statement_line,
    subject_answer_line,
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
        lines += ["", *_sentence(screen, sentence)]
    if screen.below_only:
        lines += ["", below_only_summary(screen), BELOW_NOTE]
        for below in screen.below_only:
            lines += [below_only_line(below), *_changed(screen, below.changes)]
    if screen.kept:
        lines += [
            "",
            kept_summary(screen),
            KEPT_NOTE,
            *(f"{_INDENT}{statement_line(s)}" for s in screen.kept),
        ]
    if screen.shown_before:
        lines += ["", shown_before_line(screen)]
    if screen.not_yet:
        lines += ["", NOT_YET_HEAD]
        for item in screen.not_yet:
            lines += [not_yet_line(item), f"{_INDENT}{how_to_find_out_line(item)}"]
    figures = figures_of(screen)
    if figures:
        first = figures[0]
        lines += ["", figure_ask(_shown(screen, first.design_id), first.figure)]
    lines += ["", VIEW_LABEL, VIEW_NOTE]
    if screen.next_options:
        lines += [
            "",
            NEXT_LABEL,
            NEXT_NOTE,
            *(f"{_INDENT}{next_option_line(o)}" for o in screen.next_options),
        ]
    lines += ["", *_reply_shape(screen)]
    return "\n".join(lines)


def _shown(screen: StrengthScreen, design_id: str) -> AnalysisShown:
    return next(a for a in _analyses(screen) if a.design_id == design_id)


def _sentence(screen: StrengthScreen, sentence: SentenceShown) -> list[str]:
    lines = [
        source_line(sentence),
        f"{sentence.number}. {sentence.text}",
        change_line(sentence),
        *([raised_line(sentence)] if sentence.raised else []),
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
            lines += [
                below_summary(source),
                *_changed(screen, source.changes),
                BELOW_NOTE,
            ]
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


def _changed(screen: StrengthScreen, changes: tuple[ChangedBelow, ...]) -> list[str]:
    return [
        line
        for change in changes
        for line in (
            f"{_INDENT}{statement_line(change.statement)}"
            # Never on a statement that goes: the note is of what is written.
            + (
                ""
                if change.change in ("removed", "before")
                else against_note(screen, change.statement, subject=False)
            )
            + f"（{CHANGE_WORDS[change.change]}）",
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
    if screen.kept:
        lines += ["", REPLY_REMOVED, removed_line(screen.kept[0].text)]
    lines += ["", REPLY_VIEW, reply_view_line()]
    if screen.next_options:
        lines += ["", REPLY_NEXT, next_line(screen.next_options[0], NEXT_WHY_LABEL)]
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
    removed: Sequence[str] = (),
    *,
    with_view: bool = False,
    decision: tuple[NextOption, str] | None = None,
) -> SaidAfter:
    """What the chat says once the analyst has chosen: the proposal and what each choice writes.

    *choices* gives the choice of each sentence by its number; *set_aside*
    gives, by design id, why its result is not used yet. A choice for a
    sentence set aside is dropped, as the page drops it. *removed* names, by
    its text, each kept statement taken out of the answer; *with_view* says the
    reply holds the analyst's view, a statement that stays. *decision* is the
    option the reply names for the next decision, with its reason. What is
    missing is said with the words the page says it with.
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
    kept_texts = [statement.text for statement in screen.kept]
    for text in removed:
        if text not in kept_texts:
            raise ValueError(
                f"removed: {text!r} is not one of the statements this round "
                "does not change"
            )
    lines: list[str] = []
    missing: list[str] = []
    kept: dict[int, StrengthChoice] = {}
    stays = with_view or len(set(removed)) < len(kept_texts)
    for sentence in screen.sentences:
        rests = {a.design_id for a in sentence.analyses}
        lines += ["", f"{sentence.number}. {sentence.text}"]
        # A rewritten statement stays or is rewritten: either way one is left.
        stays = stays or sentence.replaces is not None
        if rests.intersection(set_aside):
            lines.append(set_aside_note(sentence))
            continue
        chosen = choices.get(sentence.number)
        if chosen is None:
            if sentence.raised:
                lines.append(RAISED_KEPT)
            else:
                missing.append(f"{sentence.number} {NEED_STRENGTH}")
            continue
        stays = True
        if not sentence.can_choose(chosen):
            raise ValueError(
                f"choices: sentence {sentence.number} cannot be {chosen.value}"
            )
        kept[sentence.number] = chosen
        lines += [
            chose_line(chosen),
            proposed_line(sentence, chosen),
            WRITTEN_HEAD,
            *(
                f"{_INDENT}{statement_line(s)}{against_note(screen, s, subject=True)}"
                for s in sentence.variants[chosen]
            ),
            # What is said to the customer comes right after what goes on record.
            SPOKEN_HEAD,
            f"{_INDENT}{sentence.spoken[chosen]}",
        ]
    missing += [
        f"{design_id} {NEED_WHY}"
        for design_id in offered
        if design_id in set_aside and not " ".join(set_aside[design_id].split())
    ]
    if removed:
        lines += ["", *(removed_line(text) for text in dict.fromkeys(removed))]
        if not stays:
            missing.append(NEED_ONE)
    if screen.next_options:
        lines += ["", next_line(*decision) if decision else next_line(None)]
        if decision and not " ".join(decision[1].split()):
            missing.append(NEED_NEXT_WHY)
    lines += _spoken(screen, kept, set_aside, removed)
    tail = (
        ["、".join(missing)]
        if missing
        else [TO_WRITE if screen.sentences else TO_WRITE_BELOW_ONLY]
    )
    return SaidAfter(
        "\n".join([*lines, "", *tail]).strip("\n"), None if missing else kept
    )


def _spoken(
    screen: StrengthScreen,
    chosen: Mapping[int, StrengthChoice],
    set_aside: Mapping[str, str],
    removed: Sequence[str],
) -> list[str]:
    """The answer to the subject as it is spoken, then the expected questions.

    A sentence not chosen yet only marks its place; one that rests on an
    analysis set aside is not written, so it has none (US-6 AC 5), and the
    statement it would have rewritten stays, said as it was written. So does
    the statement of a sentence raised for another look and left unchosen. A
    kept statement taken out of the answer has no line.
    """
    if not screen.spoken_answer:
        return []
    by_number = {sentence.number: sentence for sentence in screen.sentences}
    left_out = {
        sentence.number
        for sentence in screen.sentences
        if {a.design_id for a in sentence.analyses}.intersection(set_aside)
    }
    unwritten = left_out | {
        sentence.number
        for sentence in screen.sentences
        if sentence.raised and sentence.number not in chosen
    }
    lines = ["", SPOKEN_ANSWER_HEAD, spoken_answer_lead(screen.subject, on_page=False)]
    for part in screen.spoken_answer:
        if part.sentence is None:
            if part.kept is None or screen.kept[part.kept].text not in removed:
                lines.append(f"{_INDENT}{part.text}")
        elif part.sentence in chosen:
            spoken = by_number[part.sentence].spoken[chosen[part.sentence]]
            lines.append(f"{_INDENT}{spoken}")
        elif part.sentence not in unwritten:
            lines.append(f"{_INDENT}{spoken_unpicked(part.sentence)}")
        elif part.text:
            lines.append(f"{_INDENT}{part.text}")
    if screen.questions:
        lines += ["", QUESTIONS_HEAD]
    for question in screen.questions:
        if question.bears_on in left_out:
            answer = QUESTION_SET_ASIDE
        elif question.bears_on in chosen:
            answer = question.answers[chosen[question.bears_on]]
        else:
            answer = question_unpicked(question)
        lines += [question.question, f"{_INDENT}{answer}"]
    return lines


def said_for_review(screen: StrengthScreen, review: list[str]) -> str:
    """What the chat says of a reply that asks for a review first: it chooses nothing."""
    offered = review_ids(screen)
    for design_id in review:
        if design_id not in offered:
            raise ValueError(
                f"review: {design_id} is not offered a review on this screen"
            )
    return "\n".join([*(reply_review_line(d) for d in review), REVIEW_HELD])


def said_after_writing(confirmed: ConfirmedScreen) -> str:
    """What the chat says once the round is written (US-8 AC 1-3).

    The answer to the subject in full, then how it is said, as the page says
    it. An answer below is said by how many statements changed; a statement
    said less strongly, below or above, is said in full.
    """
    lines = [
        subject_answer_line(confirmed),
        *(f"{_INDENT}{statement_line(s)}" for s in confirmed.answer),
    ]
    if confirmed.spoken:
        lines += ["", CONFIRMED_HEAD]
        if confirmed.joined:
            lines += ["", JOINED_HEAD, f"{_INDENT}{confirmed.joined}"]
        lines += [
            "",
            SPOKEN_ANSWER_HEAD,
            spoken_answer_lead(confirmed.subject, on_page=False),
            *(f"{_INDENT}{line}" for line in confirmed.spoken),
        ]
    if confirmed.below:
        lines += ["", *(changed_count_line(changed) for changed in confirmed.below)]
    weakened = [s for s in confirmed.said_less if s.weakened.after is not None]
    if weakened:
        lines += ["", WEAKENED_HEAD]
        for said in weakened:
            after = said.weakened.after
            assert after is not None
            lines += [
                f"{_INDENT}{said_less_answer(confirmed, said)}: "
                f"{statement_line(said.weakened.before)}",
                f"{_INDENT * 2}→ {statement_line(after)}",
            ]
    removed = [s for s in confirmed.said_less if s.weakened.after is None]
    if removed:
        lines += ["", REMOVED_HEAD]
        lines += [
            f"{_INDENT}{said_less_answer(confirmed, said)}: "
            f"{statement_line(said.weakened.before)}"
            for said in removed
        ]
    return "\n".join(lines)
