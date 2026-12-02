"""The proposal of a round on disk, and the draft of the subject a choice gives (ADR-0081).

``.insight/themes/{theme_id}_proposal.yaml`` is written by ``tree_io propose``
only, after every statement in it passed the check of a draft. Nothing here
writes: the readers of the file (the tree page, and the confirmation that
writes the answers) start from these functions.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from insight_blueprint.models.common import THEME_ID_PATTERN
from insight_blueprint.models.proposal import RoundProposal, StrengthChoice
from insight_blueprint.models.tree import AnswerStatement, QuestionTree
from skills._shared.design_io import DEFAULT_BASE_DIR, read_yaml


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
    saved = read_yaml(proposal_path(theme_id, base_dir))
    return RoundProposal.model_validate(saved) if saved else None


def subject_draft(
    tree: QuestionTree,
    proposal: RoundProposal,
    choices: Sequence[StrengthChoice | None],
) -> list[AnswerStatement]:
    """The statements of the subject once each sentence is written as chosen.

    *choices* holds one entry per sentence of *proposal*, in order; None leaves
    the sentence out, and the statement it would rewrite stays. A chosen variant
    takes the place of the statement it rewrites, or goes to the end. The check
    before the screen and the confirmation after it both build the draft here,
    so what was checked is what is written.
    """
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
        written.append(variant.statements)
    return _with_sentences(tree, proposal, written)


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
    current = tree.root().current_answer()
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
