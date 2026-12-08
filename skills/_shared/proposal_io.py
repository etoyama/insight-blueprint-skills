"""The proposal of a round: written, confirmed and said in one go (ADR-0078, ADR-0081).

``propose`` writes the proposal of the round, ``confirm`` writes the answers the
analyst chose on the strength screen, and ``join`` keeps the answer to the subject
said in one go. Each is checked on the path ``tree_io answer`` takes, and only
``confirm`` writes the tree. The CLI of ``tree_io`` runs them.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from insight_blueprint.models.delegation import DelegatedGate
from insight_blueprint.models.design import TERMINAL_STATUSES, DesignStatus
from insight_blueprint.models.proposal import (
    ProposedSentence,
    RaisedKind,
    RoundProposal,
    StrengthChoice,
)
from insight_blueprint.models.tree import AnswerStatement, QuestionTree, StatementKind
from skills._shared._atomic import atomic_write_yaml, write_lock
from skills._shared.design_io import DEFAULT_BASE_DIR, load_design
from skills._shared.tree_check import designs_without_verdict
from skills._shared.tree_delegation import require_judgment
from skills._shared.tree_io import (
    DraftCheck,
    RoundCheck,
    checked_round,
    draft_check,
    dump_model,
    save_checked,
)
from skills._shared.tree_proposal import (
    chosen_of,
    confirmed_answers,
    left_out_below,
    load_proposal,
    proposal_path,
    require_no_review,
    require_set_aside,
    reworded_kept,
    set_aside_offered,
    spoken_lines,
    subject_draft,
)
from skills._shared.tree_read import analysed_since_of, load_tree_model


class ConfirmCheck(RoundCheck):
    """What ``confirm`` gives back: the result of ``answer``, and whether the decision is written."""

    decided: bool


def propose(
    theme_id: str,
    *,
    sentences: list[dict],
    answers: list[dict] | None = None,
    left_out: dict[str, str] | None = None,
    review_advised: list[str] | None = None,
    spoken_kept: dict[str, str] | None = None,
    expected_questions: list[dict] | None = None,
    not_yet: list[dict] | None = None,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Write the proposal of the round, if every statement in it passes the check.

    *sentences* are the sentences of the subject that change, each with the
    statements every choice of strength would write, and none when only answers
    below change; *answers* are the answers
    to the questions below, as ``answer`` takes them. The subject is checked as
    a draft once per choice (all stated, all suggested, all undetermined), each
    time with *answers*, on the path ``answer --dry-run`` takes: a statement is
    checked on its own, so the three drafts cover every variant. With any
    violation nothing is written and the result holds the ``violations``. The
    tree, the designs and the journals are never written (ADR-0081 1).

    *left_out* gives, by event id, why each result new to the list below the
    subject is cited by no sentence; *review_advised* names the designs whose
    result is better reviewed first. A proposal that does not fit the tree
    raises ``ValueError``.

    What is only said goes through the same check, as a statement that cites
    what the statements beside it cite (ADR-0081 2): the ``spoken`` of each
    variant, *spoken_kept* (how each statement no sentence rewrites is said, by
    its text), the answers of *expected_questions* and the text of *not_yet*.
    A violation of one names it in ``where``.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        proposal = RoundProposal.model_validate(
            {
                "theme_id": theme_id,
                "round": tree.current_round(),
                "decisions": len(tree.decisions),
                "sentences": sentences,
                "answers": answers or [],
                "left_out": left_out or {},
                "review_advised": review_advised or [],
                "spoken_kept": [
                    {"text": text, "spoken": spoken}
                    for text, spoken in (spoken_kept or {}).items()
                ],
                "expected_questions": expected_questions or [],
                "not_yet": not_yet or [],
            }
        )
        _require_it_fits(tree, proposal, base_dir)
        violations = _proposal_violations(tree, proposal, base_dir)
        if violations:
            return {"written": False, "violations": violations}
        path = proposal_path(theme_id, base_dir)
        atomic_write_yaml(path, dump_model(proposal))
        return {
            "written": True,
            "path": str(path),
            "round": proposal.round,
            "violations": [],
        }


def confirm(
    theme_id: str,
    *,
    round: int,  # noqa: A002 - the word of the reply's first line
    choices: dict[str, str],
    set_aside: list[str] | None = None,
    removed: list[str] | None = None,
    view: dict | None = None,
    delegated: str | None = None,
    dry_run: bool = False,
    base_dir: Path = DEFAULT_BASE_DIR,
) -> ConfirmCheck | DraftCheck:
    """Write the answers the analyst chose on the strength screen (ADR-0078, US-4).

    *round* is the round the reply names, the one the proposal would write;
    *choices* gives the choice of each sentence by its number from 1;
    *set_aside* names the analyses whose result is not used yet, each marked
    with ``design_io not-used-yet`` before the write; *removed* names, by its
    text, each statement of the subject no sentence rewrites that the analyst
    takes out of the answer; *view* is the analyst's view as a statement. The answers are checked and written as ``answer`` writes them,
    and the proposal then keeps the choices. With *dry_run* nothing is
    written and the result is the one ``answer --dry-run`` gives.

    ``decided`` says whether a decision was written since the proposal: the
    decision of the reply is written after the answers, once (US-8 AC 5).

    The same reply again writes no other round: the draft is built on the
    answer the proposal was written on, so the answers are unchanged, and the
    choices are recorded if a stop left them out (US-4 AC 5).

    *delegated* is the id of the judgment of the gate ``strength`` the dialogue
    agent answered for the analyst (ADR-0086 5). Every statement written from
    a chosen variant then names it, and without it those statements name none;
    a statement no sentence rewrites keeps what it has. The reply is taken only
    if ``tree_io judge`` wrote that judgment for *round* under the scope in
    force, and it brings no *view* and no *removed*: the analyst's own words
    are not the agent's to write, nor a statement of the answer the agent's to drop. Once the round is written the judgment is not asked for
    again, and the reply is taken only if the round holds exactly its answers,
    marks included.
    """
    set_aside = set_aside or []
    stated_view = None if view is None else AnswerStatement.model_validate(view)
    if stated_view is not None and stated_view.delegated is not None:
        raise ValueError(
            "view: it holds delegated, and the view of the analyst is no "
            "delegated judgment"
        )
    if delegated is not None and view is not None:
        raise ValueError(
            "view: a round confirmed under a delegated judgment takes no view; "
            "the analyst writes it once back"
        )
    if delegated is not None and removed:
        raise ValueError(
            "removed: a round confirmed under a delegated judgment removes no "
            "statement; the judgment chooses how strongly a sentence is said, "
            "and the analyst removes one once back"
        )
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        proposal = load_proposal(theme_id, base_dir)
        if proposal is None:
            raise ValueError(f"no proposal of {theme_id} to confirm: write one first")
        if round != proposal.writes_round:
            raise ValueError(
                f"the reply answers round {round}, and the proposal on file writes "
                f"round {proposal.writes_round}: show the screen again and take the "
                "reply to it"
            )
        # A round already written was checked when it was written, and the
        # marks it holds are compared with this reply below. The confirm that
        # answers the subject can end its own scope, so asking again would
        # trap the same reply after a stop.
        if delegated is not None and tree.current_round() != round:
            # Before any write of the reply, and before the check without one.
            require_judgment(
                tree, delegated, DelegatedGate.strength, str(round), base_dir
            )
        chosen = chosen_of(
            proposal, choices, set_aside, set_aside_offered(proposal, base_dir)
        )
        if proposal.chosen is not None and proposal.chosen != chosen:
            raise ValueError(
                f"the proposal of round {round} is confirmed with other choices: "
                "it is not written again"
            )
        if tree.current_round() not in (proposal.round, round):
            raise ValueError(
                f"the tree holds round {tree.current_round()}, past the proposal: "
                "write the proposal again"
            )
        if not dry_run:
            # The check comes before any write of the reply, the marks included.
            require_set_aside(set_aside, base_dir)
        answers = [
            dump_model(draft)
            for draft in confirmed_answers(
                tree,
                proposal,
                chosen,
                set_aside,
                stated_view,
                removed or [],
                delegated,
            )
        ]
        require_no_review(answers, base_dir)
        if dry_run:
            return draft_check(theme_id, answers, base_dir, marks_given=True)
        # Whether the decision of this reply is written: the steps run again
        # with the same reply after a stop, and it is never written twice.
        decided = len(tree.decisions) > proposal.decisions
        check, written = checked_round(theme_id, answers, base_dir, marks_given=True)
        # A reply that does not pass records no choice, whether or not a stop
        # left its round written.
        if written is None:
            return ConfirmCheck(**check, decided=decided)
        if tree.current_round() == round:
            if check["written"]:
                raise ValueError(
                    f"round {round} is written with other answers than this reply"
                )
        elif check["written"]:
            save_checked(written, theme_id, base_dir)
            check["round"] += 1
        confirmed = proposal.model_copy(update={"chosen": chosen})
        atomic_write_yaml(proposal_path(theme_id, base_dir), dump_model(confirmed))
        return ConfirmCheck(**check, decided=decided)


def join(
    theme_id: str, *, text: str, base_dir: Path = DEFAULT_BASE_DIR
) -> dict[str, Any]:
    """Keep *text*, the answer to the subject said in one go, if it passes the check.

    Only a proposal whose confirmation wrote its round takes one (ADR-0081 10).
    It rests on every statement of the answer to the subject as confirmed, so it
    is checked as a statement of the subject that cites what they cite. With a
    violation nothing is kept and the result holds the ``violations``. It is
    written once: the same text again changes nothing, and another is refused.
    """
    with write_lock(base_dir):
        tree = load_tree_model(theme_id, base_dir)
        proposal = load_proposal(theme_id, base_dir)
        if proposal is None or not proposal.wrote_its_round(tree.current_round()):
            raise ValueError(
                f"no round of {theme_id} confirmed from its proposal: the "
                "connected answer is written once the round is confirmed"
            )
        if not proposal.sentences:
            raise ValueError(
                f"the round changed no sentence of the subject of {theme_id}: "
                "there is nothing of it to say in one go"
            )
        if proposal.joined is not None:
            if proposal.joined != text:
                raise ValueError(
                    "the connected answer of this round is written once, and it is "
                    "written already"
                )
            return {"written": True, "violations": []}
        answer = tree.root().current_answer()
        if answer is None:
            raise ValueError(f"{tree.root().id} has no answer to say in one go")
        cites = list(dict.fromkeys(c for s in answer.statements for c in s.cites))
        draft = {
            "node_id": tree.root().id,
            "statements": [{"kind": "claim", "text": text, "cites": cites}],
        }
        check, _ = checked_round(theme_id, [draft], base_dir)
        if check["violations"]:
            return {
                "written": False,
                "violations": _violations_at(check, lambda _: "joined"),
            }
        # Validated, not copied: a copy skips the check that the text holds a word,
        # and would write a proposal no load can read.
        joined = RoundProposal.model_validate(
            proposal.model_dump(mode="json") | {"joined": text}
        )
        atomic_write_yaml(proposal_path(theme_id, base_dir), dump_model(joined))
        return {"written": True, "violations": []}


def _require_it_fits(
    tree: QuestionTree, proposal: RoundProposal, base_dir: Path
) -> None:
    """Raise unless *proposal* names what *tree* holds and leaves nothing unsaid."""
    root = tree.root()
    for draft in proposal.answers:
        if tree.node(draft.node_id) is root:
            raise ValueError(
                f"answers: {root.id} is the subject, whose sentences go in sentences"
            )
    current = root.current_answer()
    texts = [s.text for s in current.statements] if current else []
    rewritten = [s.replaces for s in proposal.sentences if s.replaces is not None]
    for text in rewritten:
        if texts.count(text) != 1 or rewritten.count(text) != 1:
            raise ValueError(
                f"replaces: {text!r} names one statement of the current answer "
                f"to {root.id}, and one sentence rewrites it"
            )
    for number, sentence in enumerate(proposal.sentences, start=1):
        _require_every_choice(number, sentence, base_dir)
    _require_raised_as_the_tree_says(tree, proposal, base_dir)
    if proposal.sentences:
        reworded = [s.text for s in reworded_kept(tree, proposal)]
        for text in reworded:
            if proposal.spoken_for(text) is None:
                raise ValueError(
                    f"spoken_kept: {text!r} stays in the answer to {root.id}, so "
                    "it needs how it is said to the customer"
                )
        for text in (kept.text for kept in proposal.spoken_kept):
            if text not in reworded:
                raise ValueError(
                    f"spoken_kept: {text!r} is not a statement of the answer to "
                    f"{root.id} that stays and is said in other words (one a "
                    "sentence rewrites, or the analyst's view, takes none)"
                )
    cited = set(proposal.design_ids())
    for design_id in proposal.review_advised:
        if design_id not in cited:
            raise ValueError(
                f"review_advised: no statement of the proposal cites {design_id}"
            )
        saved = load_design(design_id, base_dir)
        if saved and DesignStatus(saved["status"]) in TERMINAL_STATUSES:
            # /analysis-review refuses a finished analysis (ADR-0078 16).
            raise ValueError(
                f"review_advised: {design_id} is finished, and a finished "
                "analysis is not reviewed"
            )
    new = _new_results_left_out(tree, proposal)
    for event_id in new:
        if event_id not in proposal.left_out:
            raise ValueError(
                f"left_out: {event_id} is new below {root.id} and no sentence "
                "cites it, so it needs the reason it is left out"
            )
    for event_id in proposal.left_out:
        if event_id not in new:
            raise ValueError(
                f"left_out: {event_id} is not a new result the sentences leave out"
            )


def _require_raised_as_the_tree_says(
    tree: QuestionTree, proposal: RoundProposal, base_dir: Path
) -> None:
    """Raise unless the sentences raised for another look are the ones that may be.

    Which statement waits on a question analysed since is the command's to say,
    so the proposal rewrites each of them and names no other (US-7 AC 3). A
    statement that seems to say more is a reading, and only a claim nobody
    chose a strength for, and not the analyst's own, is read that way (AC 4).
    """
    root = tree.root()
    current = root.current_answer()
    statements = {s.text: s for s in current.statements} if current else {}
    analysed = {
        found.statement.text: found.node_ids
        for found in analysed_since_of(tree, base_dir)
    }
    rewritten = {s.replaces for s in proposal.sentences}
    for text, node_ids in analysed.items():
        if text not in rewritten:
            raise ValueError(
                f"sentences: {text!r} was left undetermined and {', '.join(node_ids)} "
                "is analysed since, so a sentence rewrites it (raised_for "
                "analysed_since, or a rewrite for a new result)"
            )
    for number, sentence in enumerate(proposal.sentences, start=1):
        raised = sentence.raised_for
        # The model gives a raised sentence a statement to rewrite.
        if raised is None or sentence.replaces is None:
            continue
        if raised.kind is RaisedKind.analysed_since:
            if sentence.replaces not in analysed:
                raise ValueError(
                    f"raised_for: sentence {number} is analysed_since, and changes "
                    f"names no analysed question for {sentence.replaces!r}"
                )
            continue
        replaced = statements[sentence.replaces]
        if replaced.kind is not StatementKind.claim:
            raise ValueError(
                f"raised_for: sentence {number} is says_more, and only a claim "
                "says more than its records"
            )
        # A strength chosen on a delegated judgment was not the analyst's choice:
        # it is offered to them again (Epic 39 US-3).
        if replaced.strength is not None and replaced.delegated is None:
            raise ValueError(
                f"raised_for: sentence {number} is says_more, and the analyst "
                "chose the strength of the statement it rewrites"
            )
        if replaced.analyst_view:
            raise ValueError(
                f"raised_for: sentence {number} is says_more, and the statement "
                "it rewrites is the view of the analyst, which is never reworded"
            )


def _require_every_choice(
    number: int, sentence: ProposedSentence, base_dir: Path
) -> None:
    """Raise unless *sentence* holds the choices the analyst can make, and no other.

    A sentence that cites a confirmation without a verdict is suggested at
    most (``designs_without_verdict``, ADR-0079 7), so the screen never offers
    a choice with nothing to write, and never withholds one without that reason.
    """
    capped = designs_without_verdict(sentence.design_ids(), base_dir)
    held = {v.choice for v in sentence.variants}
    for choice in StrengthChoice:
        allowed = not (capped and choice is StrengthChoice.stated)
        if allowed and choice not in held:
            raise ValueError(
                f"variants: sentence {number} needs what {choice.value} would write"
            )
        if not allowed and choice in held:
            raise ValueError(
                f"variants: sentence {number} cites {', '.join(sorted(capped))}, "
                "which has no verdict, so it holds no stated"
            )


def _new_results_left_out(tree: QuestionTree, proposal: RoundProposal) -> list[str]:
    """The results new to the list below the subject that no variant cites."""
    return [
        row.event_id
        for row in left_out_below(tree, proposal)
        if not row.shown_before and row.last_cited_round is None
    ]


def _proposal_violations(
    tree: QuestionTree, proposal: RoundProposal, base_dir: Path
) -> list[dict]:
    """What the check of a draft reports for the proposal, each violation once."""
    below = [dump_model(draft) for draft in proposal.answers]
    found: list[dict] = []
    for choice in StrengthChoice:
        picked = [
            choice if sentence.variant(choice) else None
            for sentence in proposal.sentences
        ]
        statements = subject_draft(tree, proposal, picked)
        subject = (
            [
                {
                    "node_id": tree.root().id,
                    "statements": [dump_model(s) for s in statements],
                }
            ]
            if statements
            else []
        )
        # The statements that stay come from the tree, with the marks they hold.
        check, _ = checked_round(
            proposal.theme_id, [*below, *subject], base_dir, marks_given=True
        )
        found += [v for v in check["violations"] if v not in found]
    return found + _spoken_violations(tree, proposal, base_dir)


def _spoken_violations(
    tree: QuestionTree, proposal: RoundProposal, base_dir: Path
) -> list[dict]:
    """What the check of a draft reports for what the proposal only says.

    Each line is checked as a statement of the subject that cites what the line
    rests on, and a violation names the field that holds the line, not a place
    in an answer: no answer holds it.
    """
    lines = spoken_lines(tree, proposal)
    if not lines:
        return []
    draft = {
        "node_id": tree.root().id,
        "statements": [
            {"kind": "claim", "text": line.text, "cites": line.cites} for line in lines
        ],
    }
    check, _ = checked_round(proposal.theme_id, [draft], base_dir)
    return _violations_at(check, lambda v: lines[v["statement"] - 1].where)


def _violations_at(check: RoundCheck, where: Callable[[dict], str]) -> list[dict]:
    """The violations of *check* in a line no answer holds, each named by *where* it is.

    The round and the place in an answer are dropped: the line is in neither.
    """
    return [
        {k: v for k, v in violation.items() if k not in ("round", "statement")}
        | {"where": where(violation)}
        for violation in check["violations"]
    ]
