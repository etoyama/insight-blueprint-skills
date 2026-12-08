"""What the strength screen shows: the proposal of a round read with the records (ADR-0078).

Pure: no I/O and no markup. ``screen_of`` turns the proposal, the tree and the
analysis notes into the values and the sentences a screen lays out, so the tree
page and the chat say the same thing from the same output (ADR-0072, ADR-0081 8).
Every statement comes from the proposal, which holds only checked ones; every
other sentence is worded in ``strength_words``, from a value of the records.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Final, Literal

from insight_blueprint.models.analysis_stage import AnalysisStage
from insight_blueprint.models.proposal import (
    ExpectedQuestion,
    NotYet,
    ProposedSentence,
    RaisedKind,
    RoundProposal,
    StrengthChoice,
)
from insight_blueprint.models.tree import (
    Answer,
    AnswerDraft,
    AnswerStatement,
    QuestionTree,
    StatementKind,
    TreeDecisionKind,
    design_id_of,
)
from skills._shared.delegated_words import delegated_mark
from skills._shared.design_note import DesignNote
from skills._shared.design_note_words import verdict_word
from skills._shared.strength_words import ASKED, NOT_LOOKED_INTO, against_note
from skills._shared.tree_changes import BelowChange, Weakened, statement_change
from skills._shared.tree_check import CitedEvent
from skills._shared.tree_proposal import kept_statements, left_out_below
from skills._shared.tree_words import (
    CHOICE_WORDS,
    KIND_WORDS,
)


@dataclass(frozen=True)
class FigureShown:
    number: int
    file: str  # a bare file name under notebooks/
    title: str
    axes: str
    how_to_read: str


# The analyst sets a result aside among the answers below that no sentence of
# the subject comes from: a place of its own, apart from the number of a sentence.
BELOW_ONLY: Final = "below_only"
SetAsidePlace = int | Literal["below_only"]


@dataclass(frozen=True)
class AnalysisShown:
    """One analysis a sentence rests on, as it reads under that sentence."""

    design_id: str
    title: str
    records: tuple[str, ...]  # the content of each event the sentence cites
    results: tuple[str, ...]  # what was compared, its value and its count
    other_metrics: int  # metrics of the verdict that have no row above
    figures: tuple[FigureShown, ...]
    verdict: (
        str | None
    )  # the verdict in the note's word, for a design that judges a hypothesis
    has_verdict: bool  # False: a sentence that cites it is suggested at most
    review_advised: bool
    # Where the analyst sets the result aside: here, or at the sentence of this
    # number, where the design came first, or BELOW_ONLY. None for a design not
    # awaiting reflection.
    set_aside_at: SetAsidePlace | None
    # Why the analyst set this result aside before, as the stage reads it
    # (StageReading); None unless the analysis is not used yet (ADR-0080 8).
    not_used_reason: str | None
    # The judgment that set it aside when it was delegated (StageReading, Epic 39).
    not_used_delegated: str | None = None

    @property
    def verdict_shown(self) -> bool:
        """Whether the verdict is said next to the sentence: there is one to say."""
        return bool(self.verdict) and self.has_verdict


@dataclass(frozen=True)
class ChangedBelow:
    """One statement of an answer below, and what the draft does with it."""

    change: BelowChange
    statement: AnswerStatement
    # What is said after the statement (``against_note``); empty for one that goes.
    note: str = ""
    left_out: tuple[
        str, ...
    ] = ()  # why each result it cites is left out of the subject


@dataclass(frozen=True)
class SourceShown:
    """A question a sentence comes from: one that links an analysis the sentence cites."""

    node_id: str
    question: str
    changes: tuple[
        ChangedBelow, ...
    ]  # its answer as the draft changes it; none without a draft
    set_aside: tuple[
        AnalysisShown, ...
    ]  # analyses only its answer cites, set aside here


@dataclass(frozen=True)
class SentenceShown:
    number: int
    sources: tuple[SourceShown, ...]
    text: str
    replaces: str | None
    analyses: tuple[AnalysisShown, ...]
    variants: Mapping[StrengthChoice, tuple[AnswerStatement, ...]]
    spoken: Mapping[StrengthChoice, str]  # how each variant is said to the customer
    proposed: StrengthChoice
    reason: str
    # What stating the sentence may run against, each already worded: the items
    # that bear on it, those that cite the same record said once (US-6 AC 4).
    warnings: tuple[str, ...]
    # Why a statement no new result bears on is offered again, already worded.
    # None for every other sentence, which is confirmed only with a choice.
    raised: str | None = None

    def can_choose(self, choice: StrengthChoice) -> bool:
        """Whether *choice* can be pressed: it has a variant, and stating needs every verdict."""
        if choice is StrengthChoice.stated and self.capped_by():
            return False
        return choice in self.variants

    def capped_by(self) -> tuple[AnalysisShown, ...]:
        """The analyses that judge a hypothesis and hold no verdict today."""
        return tuple(a for a in self.analyses if not a.has_verdict)


@dataclass(frozen=True)
class BelowOnly:
    """An answer below that no sentence of the subject comes from."""

    node_id: str
    question: str
    changes: tuple[ChangedBelow, ...]
    set_aside: tuple[AnalysisShown, ...]  # the analyses set aside here


@dataclass(frozen=True)
class SpokenPart:
    """One place in the spoken answer to the subject: a kept line, or a sentence's."""

    # How a kept statement is said. Where a sentence goes, the statement it
    # would rewrite: set aside, the answer keeps that one, said as it was
    # written. None where a sentence adds one.
    text: str | None
    sentence: int | None  # the number of the sentence whose spoken line goes here
    # The place of the kept statement this line says, in ``StrengthScreen.kept``:
    # the line goes when the analyst takes that statement out.
    kept: int | None = None


@dataclass(frozen=True)
class NextOption:
    """A question the next decision may name, with the kind the last decision makes it."""

    kind: TreeDecisionKind
    node_id: str
    question: str


@dataclass(frozen=True)
class StrengthScreen:
    theme_id: str
    round: int  # the round the proposal would write
    subject: str
    sentences: tuple[SentenceShown, ...]
    below_only: tuple[BelowOnly, ...]
    # The answer to the subject as it is spoken, in the order of its statements;
    # empty when the round changes no sentence of the subject.
    spoken_answer: tuple[SpokenPart, ...]
    questions: tuple[ExpectedQuestion, ...]
    not_yet: tuple[NotYet, ...]
    # The cited events that go against the hypothesis of their design.
    against: frozenset[str]
    # The statements of the subject no sentence rewrites, in the order of the
    # answer: they stay unless the analyst takes one out (US-7 AC 1, AC 2).
    kept: tuple[AnswerStatement, ...] = ()
    # How many results below were left out of the subject in an earlier round
    # too: only counted here (ADR-0078 4).
    shown_before: int = 0
    # What the next decision may be; none before the first decision.
    next_options: tuple[NextOption, ...] = ()


def screen_of(
    tree: QuestionTree,
    proposal: RoundProposal | None,
    notes: Mapping[str, DesignNote],
    events: Mapping[str, CitedEvent],
    without_verdict: frozenset[str],
    analysed: Mapping[str, tuple[str, ...]],
) -> StrengthScreen | None:
    """The screen of *proposal*, or None when there is nothing to choose.

    A proposal written on an earlier round, or before the last decision,
    answers a decision the tree has moved past, so it shows nothing: a
    confirmation that writes nothing leaves the round where it was (ADR-0078
    10). *without_verdict* is what
    ``tree_check.designs_without_verdict`` gives for the designs of the proposal.
    *analysed* gives, by the text of a statement the subject left undetermined,
    the nodes that analysed its question since (``tree_changes.analysed_since``).
    """
    if (
        proposal is None
        or proposal.round != tree.current_round()
        or proposal.decisions != len(tree.decisions)
    ):
        return None
    awaiting = frozenset(
        design_id
        for design_id in proposal.design_ids()
        if design_id in notes
        and notes[design_id].stage is AnalysisStage.awaiting_reflection
    )
    against = frozenset(
        event_id
        for event_id, event in events.items()
        if event.direction == "contradicts"
    )
    drafts = {draft.node_id: draft for draft in proposal.answers}
    changes = {
        node_id: _changes(tree, draft, proposal.left_out, against)
        for node_id, draft in drafts.items()
    }
    sourced = [_source_nodes(tree, sentence) for sentence in proposal.sentences]
    named = {node_id for nodes in sourced for node_id, _ in nodes}
    below_ids = [node_id for node_id in drafts if node_id not in named]
    places, here = _set_aside_places(proposal, sourced, below_ids, changes, awaiting)

    def analysis(design_id: str, cites: list[str]) -> AnalysisShown:
        return _analysis(
            design_id,
            cites,
            notes,
            events,
            has_verdict=design_id not in without_verdict,
            review_advised=design_id in proposal.review_advised,
            set_aside_at=places.get(design_id),
        )

    def sources(number: int) -> tuple[SourceShown, ...]:
        return tuple(
            SourceShown(
                node_id,
                question,
                changes.get(node_id, ()),
                tuple(analysis(d, []) for d in here.get((number, node_id), ())),
            )
            for node_id, question in sourced[number - 1]
        )

    sentences = tuple(
        _sentence(
            number,
            sentence,
            sources(number),
            analysis,
            _warnings(proposal, number),
            _raised(tree, sentence, analysed),
        )
        for number, sentence in enumerate(proposal.sentences, start=1)
    )
    below_only = tuple(
        BelowOnly(
            node_id,
            tree.node(node_id).question,
            changes[node_id],
            tuple(analysis(d, []) for d in here.get((BELOW_ONLY, node_id), ())),
        )
        for node_id in below_ids
    )
    kept = tuple(kept_statements(tree, proposal))
    return StrengthScreen(
        theme_id=tree.theme_id,
        round=proposal.writes_round,
        subject=tree.root().question,
        sentences=sentences,
        below_only=below_only,
        spoken_answer=_spoken_answer(tree, proposal, kept),
        kept=kept,
        shown_before=sum(row.shown_before for row in left_out_below(tree, proposal)),
        next_options=next_options_of(tree),
        questions=tuple(proposal.expected_questions),
        not_yet=tuple(proposal.not_yet),
        against=against,
    )


def _source_nodes(
    tree: QuestionTree, sentence: ProposedSentence
) -> tuple[tuple[str, str], ...]:
    """The nodes a sentence comes from, in the order of the tree, as (id, question)."""
    cited = set(sentence.design_ids())
    return tuple(
        (node.id, node.question)
        for node in tree.nodes
        if cited.intersection(node.design_ids)
    )


def _set_aside_places(
    proposal: RoundProposal,
    sourced: list[tuple[tuple[str, str], ...]],
    below_ids: list[str],
    changes: Mapping[str, tuple[ChangedBelow, ...]],
    awaiting: frozenset[str],
) -> tuple[dict[str, SetAsidePlace], dict[tuple[SetAsidePlace, str], tuple[str, ...]]]:
    """Where each awaiting analysis is set aside, settled before anything is shown.

    An analysis is set aside once, where it comes first: at the first sentence
    that cites it, else at the first answer a sentence comes from that writes
    it, else among the answers below no sentence comes from (``BELOW_ONLY``).
    The second value gives, by (place, node), the analyses an answer offers to
    set aside because no sentence cited them before.
    """
    places: dict[str, SetAsidePlace] = {}
    for number, sentence in enumerate(proposal.sentences, start=1):
        for design_id in sentence.design_ids():
            if design_id in awaiting:
                places.setdefault(design_id, number)
    here: dict[tuple[SetAsidePlace, str], tuple[str, ...]] = {}
    answers: list[tuple[SetAsidePlace, str]] = [
        (number, node_id)
        for number, nodes in enumerate(sourced, start=1)
        for node_id, _ in nodes
    ] + [(BELOW_ONLY, node_id) for node_id in below_ids]
    for place, node_id in answers:
        found = tuple(
            d
            for d in _designs_written(changes.get(node_id, ()))
            if d in awaiting and d not in places
        )
        places.update(dict.fromkeys(found, place))
        here[(place, node_id)] = found
    return places, here


def next_options_of(tree: QuestionTree) -> tuple[NextOption, ...]:
    """Each decision ``tree_io decide`` takes after the last one, as the screen offers it.

    A question within those the last decision named is deepened; any other
    question, the subject aside, is returned to; the investigation closes at
    the question the last decision named (``theme-decide.md``). None before
    the first decision: it is taken by ``/analysis-framing``.
    """
    if not tree.decisions:
        return ()
    last = tree.decisions[-1]
    named = set(last.node_ids())
    deepen: list[NextOption] = []
    leave: list[NextOption] = []
    for node in tree.walk():
        if node.is_root:
            continue
        inside = node.id in named or any(a.id in named for a in tree.ancestors(node.id))
        if inside:
            deepen.append(NextOption(TreeDecisionKind.deepen, node.id, node.question))
        else:
            leave.append(NextOption(TreeDecisionKind.return_, node.id, node.question))
    close = tree.node(last.node_id)
    return (
        *deepen,
        *leave,
        NextOption(TreeDecisionKind.close, close.id, close.question),
    )


def _warnings(proposal: RoundProposal, number: int) -> tuple[str, ...]:
    """What stating sentence *number* may run against: each item that bears on it.

    What cannot be said yet comes first, then the expected questions; an item
    that cites a record an earlier one cites is not said again.
    """
    items = [
        (NOT_LOOKED_INTO, item.text, item.cites)
        for item in proposal.not_yet
        if number in item.bears_on
    ] + [
        (ASKED, question.question, question.cites)
        for question in proposal.expected_questions
        if question.bears_on == number
    ]
    stated = CHOICE_WORDS[StrengthChoice.stated]
    said: set[str] = set()
    warnings = []
    for what, text, cites in items:
        if said.isdisjoint(cites):
            warnings.append(
                f"「{stated}」にすると、{what}「{text}」に抵触する可能性があります。"
            )
        said.update(cites)
    return tuple(warnings)


def _raised(
    tree: QuestionTree,
    sentence: ProposedSentence,
    analysed: Mapping[str, tuple[str, ...]],
) -> str | None:
    """Why *sentence* offers a statement of before again; None when it is not raised."""
    raised = sentence.raised_for
    if raised is None:
        return None
    if raised.kind is RaisedKind.says_more:
        return (
            "いまの答えのこの文は、もとになった分析の記録より"
            # The reason closes its sentence, however the proposal ended it.
            f"強く言っているように見えます。理由: {(raised.why or '').rstrip('。')}。"
        )
    undetermined = KIND_WORDS[StatementKind.undetermined][0].removesuffix("こと")
    # Each question by its text too: an id alone means nothing to the reader.
    nodes = "と".join(
        f"論点 {node_id}「{tree.node(node_id).question}」"
        for node_id in analysed.get(sentence.replaces or "", ())
    )
    return (
        f"いまの答えのこの文が「{undetermined}」とした点は、{nodes}で調べ終えました。"
    )


def _spoken_answer(
    tree: QuestionTree, proposal: RoundProposal, kept: tuple[AnswerStatement, ...]
) -> tuple[SpokenPart, ...]:
    """Where each line of the spoken answer goes, as ``subject_draft`` orders the statements."""
    if not proposal.sentences:
        return ()
    number_of = {
        sentence.replaces: number
        for number, sentence in enumerate(proposal.sentences, start=1)
        if sentence.replaces is not None
    }
    current = tree.root().current_answer()
    parts = [
        SpokenPart(statement.text, number_of[statement.text])
        if statement.text in number_of
        # The view of the analyst has no entry: it is said as it was written.
        else SpokenPart(
            proposal.spoken_for(statement.text) or statement.text,
            None,
            kept.index(statement),
        )
        for statement in (current.statements if current else ())
    ]
    parts += [
        SpokenPart(None, number)
        for number, sentence in enumerate(proposal.sentences, start=1)
        if sentence.replaces is None
    ]
    return tuple(parts)


def _designs_written(changes: Iterable[ChangedBelow]) -> list[str]:
    """The designs the statements a draft writes cite, in the order they are cited."""
    return list(
        dict.fromkeys(
            design_id_of(cite)
            for change in changes
            if change.change.written()
            for cite in change.statement.cites
        )
    )


def _sentence(
    number: int,
    sentence: ProposedSentence,
    sources: tuple[SourceShown, ...],
    analysis: Callable[[str, list[str]], AnalysisShown],
    warnings: tuple[str, ...],
    raised: str | None,
) -> SentenceShown:
    cited: dict[str, list[str]] = {}
    for variant in sentence.variants:
        for statement in variant.statements:
            for cite in statement.cites:
                found = cited.setdefault(design_id_of(cite), [])
                if cite not in found:
                    found.append(cite)
    return SentenceShown(
        number=number,
        sources=sources,
        text=_said_at_most(sentence),
        replaces=sentence.replaces,
        analyses=tuple(analysis(d, cites) for d, cites in cited.items()),
        variants={v.choice: tuple(v.statements) for v in sentence.variants},
        spoken={v.choice: v.spoken for v in sentence.variants},
        proposed=sentence.proposed_strength,
        reason=sentence.reason,
        warnings=warnings,
        raised=raised,
    )


def _said_at_most(sentence: ProposedSentence) -> str:
    """The sentence as it reads before a choice: the first statement of its strongest variant."""
    strongest = next(v for c in StrengthChoice if (v := sentence.variant(c)))
    return strongest.statements[0].text


def _changes(
    tree: QuestionTree,
    draft: AnswerDraft,
    left_out: Mapping[str, str],
    against: frozenset[str],
) -> tuple[ChangedBelow, ...]:
    """What *draft* changes in the current answer of its node, statement by statement."""
    node = tree.node(draft.node_id).model_copy(deep=True)
    node.answers.append(
        Answer(
            round=tree.current_round() + 1,
            root_revision=tree.current_revision().revision,
            statements=draft.statements,
        )
    )
    change = statement_change(node)

    def written(kind: BelowChange, statement: AnswerStatement) -> ChangedBelow:
        # Said once, where the answer cites the result: no list repeats it.
        reasons = dict.fromkeys(
            left_out[cite] for cite in statement.cites if cite in left_out
        )
        note = against_note(against, statement, subject=False)
        return ChangedBelow(kind, statement, note, tuple(reasons))

    return (
        *(
            written(
                BelowChange.first if change.first_answer else BelowChange.added,
                statement,
            )
            for statement in change.added
        ),
        *(
            part
            for pair in change.reworded
            for part in (
                ChangedBelow(BelowChange.before, pair.before),
                written(BelowChange.after, pair.after),
            )
        ),
        *(ChangedBelow(BelowChange.removed, s) for s in change.removed),
    )


def _content(events: Mapping[str, CitedEvent], event_id: str) -> str:
    event = events.get(event_id)
    if event is None:
        return f"記録に見つからない {event_id}"
    return f"{event.content}{delegated_mark(event.delegated)}"


def _analysis(
    design_id: str,
    cites: list[str],
    notes: Mapping[str, DesignNote],
    events: Mapping[str, CitedEvent],
    *,
    has_verdict: bool,
    review_advised: bool,
    set_aside_at: SetAsidePlace | None,
) -> AnalysisShown:
    note = notes.get(design_id)
    records = tuple(_content(events, cite) for cite in cites)
    if note is None:
        return AnalysisShown(
            design_id, "", records, (), 0, (), None, True, review_advised, None, None
        )
    design = note.design
    compared = {m.target: m.comparison for m in design.metrics if m.comparison}
    measured = note.verdict.metrics if note.verdict else ()
    # A metric is shown by what the design says it compares, never by its
    # name in the records; one the design says nothing of is only counted.
    results = tuple(
        f"{compared[m.name]} {m.value}"
        + (f"（{m.sample_size}件）" if m.sample_size else "")
        for m in measured
        if m.name in compared and m.value is not None
    )
    form = design.form()
    return AnalysisShown(
        design_id=design_id,
        title=design.title,
        records=records,
        results=results,
        other_metrics=len(measured) - len(results),
        figures=tuple(
            FigureShown(number, f.file, f.title, f.axes, f.how_to_read)
            for number, f in enumerate(note.figures, start=1)
        ),
        verdict=verdict_word(design.status) if form.judges else None,
        has_verdict=has_verdict,
        review_advised=review_advised,
        set_aside_at=set_aside_at,
        not_used_reason=note.not_used_reason,
        not_used_delegated=note.not_used_delegated,
    )


@dataclass(frozen=True)
class ChangedCount:
    """An answer below written in the confirmed round, said by how many statements changed."""

    node_id: str
    question: str
    count: int


@dataclass(frozen=True)
class SaidLess:
    """A claim the confirmed round says less strongly, with the answer it is in."""

    node_id: str  # the root for a statement of the subject
    weakened: Weakened


@dataclass(frozen=True)
class ConfirmedScreen:
    """What is said once a round is confirmed, until the next proposal replaces it."""

    theme_id: str
    round: int  # the round the confirmation wrote
    root_id: str
    subject: str
    answer: tuple[AnswerStatement, ...]  # the answer to the subject, as written
    # A round that wrote only answers below leaves the subject with an earlier round's.
    answer_round: int | None
    # How the answer is said, in the order of its statements: the spoken line
    # of the strength chosen for each sentence, and of each kept statement.
    spoken: tuple[str, ...]
    joined: str | None
    # Each expected question whose sentence was chosen, with the answer of that choice.
    questions: tuple[tuple[str, str], ...]
    not_yet: tuple[NotYet, ...]
    below: tuple[ChangedCount, ...]
    said_less: tuple[SaidLess, ...]


def confirmed_of(
    tree: QuestionTree, proposal: RoundProposal | None
) -> ConfirmedScreen | None:
    """What the confirmed *proposal* says; None unless its confirmation wrote the last round.

    The confirmation that writes nothing (every analysis set aside) leaves the
    round where it was, and the screen of choosing stays (US-4).
    """
    if proposal is None or not proposal.wrote_its_round(tree.current_round()):
        return None
    root = tree.root()
    current = root.current_answer()
    answer = tuple(current.statements) if current else ()
    chosen = proposal.chosen
    assert chosen is not None  # the proposal wrote its round once confirmed
    # The variant each sentence wrote; None for one not written.
    variants = [
        None if choice is None else sentence.variant(choice)
        for sentence, choice in zip(proposal.sentences, chosen, strict=True)
    ]
    spoken: list[str] = []
    said: set[int] = set()
    for statement in answer if proposal.sentences else ():
        found = next(
            (
                (n, variant)
                for n, variant in enumerate(variants)
                if variant is not None and statement in variant.statements
            ),
            None,
        )
        if found is None:
            # A view, a statement left as it was: said as it was written.
            spoken.append(proposal.spoken_for(statement.text) or statement.text)
        elif found[0] not in said:
            # A sentence is said once, however many statements it wrote.
            said.add(found[0])
            spoken.append(found[1].spoken)
    questions = tuple(
        (question.question, question.answers[choice])
        for question in proposal.expected_questions
        if (choice := chosen[question.bears_on - 1]) is not None
    )
    this_round = [
        node
        for node in tree.nodes
        if (last := node.current_answer()) is not None
        and last.round == tree.current_round()
    ]
    below = []
    said_less = []
    for node in this_round:
        change = statement_change(node)
        said_less += [SaidLess(node.id, w) for w in change.weakened]
        count = len(change.added) + len(change.removed) + len(change.reworded)
        if node is not root and count:
            below.append(ChangedCount(node.id, node.question, count))
    return ConfirmedScreen(
        theme_id=tree.theme_id,
        round=tree.current_round(),
        root_id=root.id,
        subject=root.question,
        answer=answer,
        answer_round=current.round if current else None,
        spoken=tuple(spoken),
        joined=proposal.joined,
        questions=questions,
        not_yet=tuple(proposal.not_yet),
        below=tuple(below),
        said_less=tuple(said_less),
    )
