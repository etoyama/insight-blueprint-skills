"""The proposal of a round on disk, and the draft of the subject a choice gives (ADR-0081).

``.insight/themes/{theme_id}_proposal.yaml`` is written by ``tree_io propose``
only, after every statement in it passed the check of a draft. Nothing here
writes: the readers of the file (the tree page, and the confirmation that
writes the answers) start from these functions.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from pydantic import ValidationError

from insight_blueprint.models.analysis_stage import NOT_USED_FROM, AnalysisStage
from insight_blueprint.models.common import THEME_ID_PATTERN
from insight_blueprint.models.design import DesignStatus
from insight_blueprint.models.proposal import RoundProposal, StrengthChoice
from insight_blueprint.models.tree import (
    Answer,
    AnswerDraft,
    AnswerStatement,
    QuestionNode,
    QuestionTree,
    design_id_of,
)
from skills._shared.design_io import DEFAULT_BASE_DIR, read_yaml
from skills._shared.design_journal import stage_reading
from skills._shared.tree_changes import UncitedBelow, uncited_below


def proposal_path(theme_id: str, base_dir: Path) -> Path:
    """The one file that holds the proposal of *theme_id*."""
    # theme_id becomes part of a path, so it is checked before any I/O.
    if not THEME_ID_PATTERN.fullmatch(theme_id):
        raise ValueError(f"Invalid theme_id '{theme_id}': must match [A-Z][A-Z0-9]*")
    return Path(base_dir) / "themes" / f"{theme_id}_proposal.yaml"


def load_proposal(
    theme_id: str, base_dir: Path = DEFAULT_BASE_DIR
) -> RoundProposal | None:
    """The proposal of *theme_id*; None when none was written."""
    path = proposal_path(theme_id, base_dir)
    saved = read_yaml(path)
    if not saved:
        return None
    try:
        return RoundProposal.model_validate(saved)
    # Name the file: a walk stopped by a broken proposal reads like a missing design (#367).
    except ValidationError as exc:
        raise ValueError(
            f"the proposal {path.name} does not read; fix it or write it again "
            f"with tree_io propose: {exc}"
        ) from exc


def subject_draft(
    tree: QuestionTree,
    proposal: RoundProposal,
    choices: Sequence[StrengthChoice | None],
    removed: Sequence[str] = (),
    delegated: str | None = None,
) -> list[AnswerStatement]:
    """The statements of the subject once each sentence is written as chosen.

    *choices* holds one entry per sentence of *proposal*, in order; None leaves
    the sentence out, and the statement it would rewrite stays. A chosen variant
    takes the place of the statement it rewrites, or goes to the end. The check
    before the screen and the confirmation after it both build the draft here,
    so what was checked is what is written.

    *removed* names, by its text, each statement no sentence rewrites that the
    analyst takes out of the answer (US-7 AC 2). Nothing else leaves it.

    *delegated* is the id of the judgment that made the choices for the
    analyst: each statement a chosen variant writes then names it. A statement
    that stays is the one the tree holds, with the mark it has (ADR-0086 5).
    """
    kept = [s.text for s in kept_statements(tree, proposal)]
    for text in removed:
        if text not in kept:
            raise ValueError(
                f"removed: {text!r} is not a statement of the answer to "
                f"{tree.root().id} that no sentence rewrites"
            )
    if len(choices) != len(proposal.sentences):
        raise ValueError(
            f"choices: one choice for each of the {len(proposal.sentences)} "
            f"sentences, got {len(choices)}"
        )
    written: list[Sequence[AnswerStatement]] = []
    for number, (sentence, choice) in enumerate(
        zip(proposal.sentences, choices, strict=True), start=1
    ):
        if choice is None:
            written.append(())
            continue
        variant = sentence.variant(choice)
        if variant is None:
            raise ValueError(f"choices: sentence {number} holds no {choice.value}")
        written.append(
            # A variant holds no mark (RoundProposal), so without a judgment
            # the statements name none, whatever the one they rewrite held.
            variant.statements
            if delegated is None
            else [
                s.model_copy(update={"delegated": delegated})
                for s in variant.statements
            ]
        )
    draft = _with_sentences(tree, proposal, written)
    # A removed text names a kept statement, and what a sentence writes is not one.
    return [
        s
        for s in draft
        if s.text not in removed or any(s in statements for statements in written)
    ]


def subject_draft_of_every_variant(
    tree: QuestionTree, proposal: RoundProposal
) -> list[AnswerStatement]:
    """The subject with every variant of every sentence: all the proposal may cite.

    Never an answer, and never checked: it tells which results below no choice
    would cite.
    """
    every = [
        [s for variant in sentence.variants for s in variant.statements]
        for sentence in proposal.sentences
    ]
    return _with_sentences(tree, proposal, every)


def _with_sentences(
    tree: QuestionTree,
    proposal: RoundProposal,
    written: Sequence[Sequence[AnswerStatement]],
) -> list[AnswerStatement]:
    # The answer the proposal was written on, so the same choices give the
    # same draft once that round is written (US-4 AC 5).
    current = _answer_as_of(tree.root(), proposal.round)
    rewritten = {
        sentence.replaces: statements
        for sentence, statements in zip(proposal.sentences, written, strict=True)
        if sentence.replaces is not None and statements
    }
    draft: list[AnswerStatement] = []
    for statement in current.statements if current else ():
        draft += rewritten.get(statement.text, [statement])
    for sentence, statements in zip(proposal.sentences, written, strict=True):
        if sentence.replaces is None:
            draft += statements
    return draft


def left_out_below(
    tree: QuestionTree, proposal: RoundProposal
) -> tuple[UncitedBelow, ...]:
    """The results cited below the subject that no variant of any sentence cites.

    Read on the tree as the proposal would leave it, with every variant in the
    subject, so a result is left out only when no choice would cite it. Those
    not ``shown_before`` are new and need their reason; the others are counted.
    """
    candidate = tree.model_copy(deep=True)
    next_round = tree.current_round() + 1
    revision = tree.current_revision().revision
    drafts = [
        *proposal.answers,
        AnswerDraft(
            node_id=tree.root().id,
            statements=subject_draft_of_every_variant(tree, proposal),
        ),
    ]
    for draft in drafts:
        node = candidate.node(draft.node_id)
        last = node.current_answer()
        # As ``answer`` writes: the same statements for the same subject add no round.
        same = last is not None and last.statements == draft.statements
        if last is None or not same or last.root_revision != revision:
            node.answers.append(
                Answer(
                    round=next_round,
                    root_revision=revision,
                    statements=draft.statements,
                )
            )
    return uncited_below(candidate).get(tree.root().id, ())


def kept_statements(
    tree: QuestionTree, proposal: RoundProposal
) -> list[AnswerStatement]:
    """The statements of the subject no sentence rewrites, in the order of the answer."""
    current = _answer_as_of(tree.root(), proposal.round)
    rewritten = {sentence.replaces for sentence in proposal.sentences}
    return [s for s in current.statements if s.text not in rewritten] if current else []


def reworded_kept(tree: QuestionTree, proposal: RoundProposal) -> list[AnswerStatement]:
    """The kept statements that are spoken in other words: all but the analyst's view.

    The view is said as the analyst wrote it (ADR-0068), so it takes no entry
    in ``spoken_kept``.
    """
    return [s for s in kept_statements(tree, proposal) if not s.analyst_view]


class SpokenLine(NamedTuple):
    """A sentence of the proposal that is said and never written to the tree."""

    where: str  # the field of the proposal that holds it
    text: str
    cites: list[str]


def spoken_lines(tree: QuestionTree, proposal: RoundProposal) -> list[SpokenLine]:
    """Every sentence the proposal only says, with the records it rests on.

    A spoken line rests on what the statements beside it cite; an item on its
    own cites. Each is checked as a statement of the subject is (ADR-0081 2).
    """
    lines = [
        SpokenLine(
            f"sentences[{number}].variants[{variant.choice.value}].spoken",
            variant.spoken,
            variant.cites(),
        )
        for number, sentence in enumerate(proposal.sentences, start=1)
        for variant in sentence.variants
    ]
    lines += [
        SpokenLine(f"spoken_kept[{s.text}]", spoken, s.cites)
        for s in reworded_kept(tree, proposal)
        if (spoken := proposal.spoken_for(s.text)) is not None
    ]
    lines += [
        SpokenLine(
            f"expected_questions[{number}].answers[{choice.value}]",
            answer,
            question.cites,
        )
        for number, question in enumerate(proposal.expected_questions, start=1)
        for choice, answer in question.answers.items()
    ]
    lines += [
        SpokenLine(f"not_yet[{number}].text", item.text, item.cites)
        for number, item in enumerate(proposal.not_yet, start=1)
    ]
    return lines


def _answer_as_of(node: QuestionNode, round_: int) -> Answer | None:
    """The answer *node* held once round *round_* was written."""
    held = [a for a in node.answers if a.round <= round_]
    return held[-1] if held else None


def chosen_of(
    proposal: RoundProposal,
    choices: Mapping[str, str],
    set_aside: Sequence[str],
    offered: Collection[str],
) -> list[StrengthChoice | None]:
    """The choice of each sentence, in order, from a reply to the screen.

    *offered* names the analyses the screen offers to set aside, as
    ``strength_chat.said_after`` takes them (``set_aside_offered``).
    *choices* names a sentence by its number on the screen, from 1. A sentence
    that rests on an analysis in *set_aside* is not written, so it takes no
    choice. A sentence raised for another look may be left without one, and
    the statement it would rewrite then stays; every other sentence needs one
    (ADR-0078 15, ADR-0080 1).
    """
    for design_id in set_aside:
        if design_id not in offered:
            raise ValueError(f"set_aside: {design_id} is not offered on this screen")
    count = len(proposal.sentences)
    if not isinstance(choices, dict) or not all(
        isinstance(key, str) and isinstance(said, str) for key, said in choices.items()
    ):
        raise ValueError("choices: an object of sentence numbers and their choices")
    for key in choices:
        if not key.isdigit() or not 1 <= int(key) <= count:
            raise ValueError(f"choices: sentence {key} is not one of the {count}")
    chosen: list[StrengthChoice | None] = []
    for number, sentence in enumerate(proposal.sentences, start=1):
        rests_on = [d for d in sentence.design_ids() if d in set_aside]
        said = choices.get(str(number))
        if rests_on:
            if said is not None:
                raise ValueError(
                    f"choices: sentence {number} rests on {', '.join(rests_on)}, "
                    "whose result is not used yet, so it takes no choice"
                )
            chosen.append(None)
            continue
        if said is None:
            if sentence.raised_for is None:
                raise ValueError(f"choices: sentence {number} has no choice")
            chosen.append(None)
            continue
        choice = StrengthChoice(said)
        if sentence.variant(choice) is None:
            raise ValueError(f"choices: sentence {number} holds no {choice.value}")
        chosen.append(choice)
    return chosen


def confirmed_answers(
    tree: QuestionTree,
    proposal: RoundProposal,
    chosen: Sequence[StrengthChoice | None],
    set_aside: Sequence[str],
    view: AnswerStatement | None,
    removed: Sequence[str] = (),
    delegated: str | None = None,
) -> list[AnswerDraft]:
    """The answers the confirmation writes, as ``tree_io answer`` takes them.

    *removed* names the statements of the subject the analyst takes out, and
    *delegated* the judgment that made the choices (``subject_draft``).

    No statement cites an analysis in *set_aside* (ADR-0080 1): an answer below
    left with none is not written, and the node keeps the one it has. The view
    goes last in the answer to the subject, in the analyst's words.
    """

    def kept(statements: Sequence[AnswerStatement]) -> list[AnswerStatement]:
        return [
            s for s in statements
            if not any(design_id_of(c) in set_aside for c in s.cites)
        ]  # fmt: skip

    answers = [
        AnswerDraft(node_id=draft.node_id, statements=statements)
        for draft in proposal.answers
        if (statements := kept(draft.statements))
    ]
    subject = subject_draft(tree, proposal, chosen, removed, delegated)
    if view is not None:
        # The view is the analyst's, and still no answer cites a result set aside.
        for design_id in dict.fromkeys(design_id_of(c) for c in view.cites):
            if design_id in set_aside:
                raise ValueError(
                    f"view: it cites {design_id}, whose result is not used yet"
                )
        subject.append(view)
    if removed and not subject:
        # An answer holds a statement or more, and is never withdrawn.
        raise ValueError(
            f"removed: the answer to {tree.root().id} is left with no statement"
        )
    if subject:
        answers.append(AnswerDraft(node_id=tree.root().id, statements=subject))
    return answers


def set_aside_offered(proposal: RoundProposal, base_dir: Path) -> list[str]:
    """The analyses of *proposal* the screen offers to set aside.

    The screen offers those awaiting their reflection; one the reply sets aside
    is marked not used yet before the confirmation reads it.
    """
    return [
        design_id
        for design_id in proposal.design_ids()
        if stage_reading(design_id, base_dir).stage in NOT_USED_FROM
    ]


def require_set_aside(set_aside: list[str], base_dir: Path) -> None:
    """Raise unless each analysis set aside holds its mark and its reason."""
    for design_id in set_aside:
        stage = stage_reading(design_id, base_dir).stage
        if stage is not AnalysisStage.not_used_yet:
            raise ValueError(
                f"{design_id} is {stage.value}: write why its result is not used "
                "yet with design_io not-used-yet first"
            )


def require_no_review(answers: list[dict], base_dir: Path) -> None:
    """Raise when an answer rests on an analysis a review holds (ADR-0078 16)."""
    cited = dict.fromkeys(
        design_id_of(cite)
        for entry in answers
        for statement in entry["statements"]
        for cite in statement["cites"]
    )
    for design_id in cited:
        status = stage_reading(design_id, base_dir).status
        if status in (DesignStatus.in_review, DesignStatus.revision_requested):
            raise ValueError(
                f"{design_id} is {status.value}: an answer rests on it, so its "
                "review is approved, or its revision done, before the round is "
                "confirmed"
            )
