"""What the strength screen shows: the proposal of a round read with the records (ADR-0078).

Pure: no I/O and no markup. ``screen_of`` turns the proposal, the tree and the
analysis notes into the values and the sentences a screen lays out, so the tree
page and the chat say the same thing from the same output (ADR-0072, ADR-0081 8).
Every statement comes from the proposal, which holds only checked ones; every
other sentence is worded here, from a value of the records.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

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
from skills._shared.design_note import DesignNote, verdict_word
from skills._shared.tree_changes import Weakened, statement_change
from skills._shared.tree_check import CitedEvent
from skills._shared.tree_proposal import kept_statements, left_out_below
from skills._shared.tree_words import (
    CHOICE_WORDS,
    DECISION_LABELS,
    KIND_WORDS,
    NEXT_QUESTION_HEADING,
    SUBJECT,
    reflection,
    strength_mark,
    view_mark,
)

HEADING = f"今回の分析結果で、{SUBJECT}への答えをどう更新するか"
HEADING_BELOW_ONLY = "今回の分析結果で、論点への答えをどう更新するか"
CHOICES_MEAN = (
    "選び方は3つです。"
    f"「{CHOICE_WORDS[StrengthChoice.stated]}」は言い切ります。"
    f"「{CHOICE_WORDS[StrengthChoice.suggested]}」は、そう見えるというところにとどめます。"
    f"「{CHOICE_WORDS[StrengthChoice.undetermined]}」は、"
    f"答えに「{KIND_WORDS[StatementKind.undetermined][0]}」として書きます。"
)
LAID_OUT = "文ごとに、もとになった分析の記録と結果を並べました。確かめてから選べます。"
SET_ASIDE = "今回はまだ答えに使わない"
ONCE_CHOSEN = (
    f"選ぶと、{SUBJECT}への答えに書く文と、顧客や読者に話すときの言い方が決まります。"
    f"分析の結果そのものに気になる点があれば、「{SET_ASIDE}」を選んでください。"
)
ASK_STRENGTH = "この文を、顧客や読者にどこまで言い切るか"
WRITTEN_HEAD = f"{SUBJECT}への答えに書く文"
SPOKEN_HEAD = "顧客や読者に話すときの言い方"
NOT_YET_HEAD = "今回の分析結果からは、まだ言えないこと"
SPOKEN_ANSWER_HEAD = f"顧客や読者に、{SUBJECT}への答えを話すときの言い方"
# Said on the page only: there the lines wait for a choice pressed above them.
SPOKEN_ANSWER_FILLS = "上で選ぶと、今回の文の言い方がここに入ります。"
ASKED = "顧客や読者に聞かれたら答えに困りそうなこと"
QUESTIONS_HEAD = f"{ASKED}（想定問答）"
QUESTION_SET_ASIDE = (
    "今回は答えに使わない分析結果に関わる問いなので、答えの案を出しません。"
)
NOT_LOOKED_INTO = "まだ調べていないこと"
# ADR-0076 4: said of a statement that cites a result against the hypothesis
# of its design anywhere but in a caution.
AGAINST_THE_HYPOTHESIS = "分析設計の検証仮説には逆らう結果"
BELOW_NOTE = (
    "論点の答えには、調べて分かったことを書きます。"
    f"どこまで言い切るかを選ぶのは、{SUBJECT}の文だけです。"
)
SET_ASIDE_WHY = "この結果のどこが気になるか（書いた内容は、この分析の記録に残ります）"
VIEW_LABEL = "あなたの見立て"
VIEW_NOTE = (
    f"（任意）今回の結果が{SUBJECT}への答えにどう効くかを、あなたの言葉で書けます。"
    f"書くと、そのまま{SUBJECT}への答えの1文になります。"
)
GATHER_BUTTON = "選んだ内容を、チャットに貼る文にまとめる"
GATHERED_LABEL = "チャットに貼る文"
ONCE_PASTED = (
    f"まとめた文をチャットに貼ると、選んだとおりに{SUBJECT}への答えを書きます。"
    "貼るまでは、答えも分析の記録も変わりません。"
)
ONCE_PASTED_BELOW_ONLY = (
    "まとめた文をチャットに貼ると、そのとおりに論点への答えを書きます。"
    "貼るまでは、答えも分析の記録も変わりません。"
)
GATHERED_DONE = "下の文をチャットに貼ってください。"
# The words the gathered text is made of. The script holds none of them.
GATHERED_SENTENCE = "の文"
GATHERED_SET_ASIDE = f"の結果は{SET_ASIDE}"
GATHERED_VIEW = "見立て"
NEED_STRENGTH = "の文を、どこまで言い切るかがまだ選ばれていない"
NEED_WHY = "の結果のどこが気になるかがまだ書かれていない"
REVIEW_WHY = (
    "この結果は、先にレビューを受けることを勧めます。"
    "集計した数が正しいかを、同じデータの中で合計が合うかでしか確かめておらず、"
    "公表されている数や別の台帳の数とは比べていないためです。"
    "データを抜き出す期間や条件を間違えていても、この確かめ方では気づけません。"
)
REVIEW_WHAT = (
    "レビューでは、別のエージェントが分析ノート、計算結果、図を読み、"
    "比べ方が問いに合っているか、ほかの説明がつかないかを確かめて、コメントを残します。"
)
REVIEW_FIRST = "先にレビューを受ける"
REVIEW_NOTE = (
    "レビューを受けるので、今回は答えを更新しません。"
    "どこまで言い切るかは、レビューの後にこの画面をもう一度出したときに選びます。"
    "まとめた文を貼ると、レビューが始まります。"
)
GATHERED_REVIEW = "の結果は、答えを更新する前にレビューを受ける"
GATHERED_DONE_REVIEW = f"{GATHERED_DONE}レビューが始まり、答えは更新しません。"
KEPT_NOTE = "今回の分析結果が関わらない文です。"
# Said on the page only: there a statement is taken out by its box.
KEPT_MARK = "答えから外したい文があれば、印を付けてください。"
REMOVE = "答えから外す"
GATHERED_REMOVED = "答えから外す文"
NEED_ONE = "外すと答えの文が1つも残らない"
# Said of a sentence raised for another look: it needs no choice (ADR-0078 15).
RAISED_KEPT = "選ばなければ、いまの答えの文がそのまま残ります。"
UNDO_NOTE = "押した選び方をもう一度押すと、選んでいない状態に戻ります。"
# The next decision, taken in the same reply as the strengths (US-8 AC 5).
NEXT_LABEL = "次にどの論点を調べるか"
NEXT_NOTE = (
    f"いま調べた論点の中へ進むと「{DECISION_LABELS[TreeDecisionKind.deepen]}」、"
    f"ほかの論点へ移ると「{DECISION_LABELS[TreeDecisionKind.return_]}」になります。"
)
NOT_DECIDED = "まだ決めない"
NEXT_WHY_LABEL = "その論点を選ぶ理由"
GATHERED_NEXT = NEXT_QUESTION_HEADING
# The reason goes in brackets after the option, on the page and in the chat.
NEXT_WHY_OPEN = "（理由: "
NEXT_WHY_CLOSE = "）"
NEED_NEXT_WHY = f"{NEXT_QUESTION_HEADING}を選ぶ理由がまだ書かれていない"
# Said once the round is confirmed (US-8 AC 1-3).
CONFIRMED_HEAD = f"確定した{SUBJECT}への答えの話し方"
JOINED_HEAD = f"{SUBJECT}への答えを、ひと続きで話すなら"
WEAKENED_HEAD = "前の回より弱まった文"
REMOVED_HEAD = "答えから外した文"
# What a statement of an answer below does to that answer.
CHANGE_WORDS = {
    "first": "初めての答えに書く文",
    "added": "足す文",
    "removed": "外す文",
    "before": "書き換える前の文",
    "after": "書き換えた後の文",
}


@dataclass(frozen=True)
class FigureShown:
    number: int
    file: str  # a bare file name under notebooks/
    title: str
    axes: str
    how_to_read: str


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
    # number, where the design came first. None for a design not awaiting reflection.
    set_aside_at: int | None


@dataclass(frozen=True)
class ChangedBelow:
    """One statement of an answer below, and what the draft does with it."""

    change: str  # a key of CHANGE_WORDS
    statement: AnswerStatement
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
    awaiting = {
        design_id
        for design_id in proposal.design_ids()
        if design_id in notes
        and notes[design_id].stage is AnalysisStage.awaiting_reflection
    }
    first_at: dict[str, int] = {}
    for number, sentence in enumerate(proposal.sentences, start=1):
        for design_id in sentence.design_ids():
            if design_id in awaiting:
                first_at.setdefault(design_id, number)

    def analysis(design_id: str, cites: list[str]) -> AnalysisShown:
        return _analysis(
            design_id,
            cites,
            notes,
            events,
            has_verdict=design_id not in without_verdict,
            review_advised=design_id in proposal.review_advised,
            set_aside_at=first_at.get(design_id),
        )

    drafts = {draft.node_id: draft for draft in proposal.answers}
    changes = {
        node_id: _changes(tree, draft, proposal.left_out)
        for node_id, draft in drafts.items()
    }

    def set_aside_here(node_id: str, place: int) -> tuple[AnalysisShown, ...]:
        """The awaiting analyses only the answer to *node_id* cites, set aside at *place*."""
        found = [
            d
            for d in _designs_written(changes.get(node_id, ()))
            if d in awaiting and d not in first_at
        ]
        for design_id in found:
            first_at[design_id] = place
        return tuple(analysis(d, []) for d in found)

    def sources(sentence: ProposedSentence, number: int) -> tuple[SourceShown, ...]:
        cited = set(sentence.design_ids())
        return tuple(
            SourceShown(
                node.id,
                node.question,
                changes.get(node.id, ()),
                set_aside_here(node.id, number),
            )
            for node in tree.nodes
            if cited.intersection(node.design_ids)
        )

    sourced = [
        sources(sentence, number)
        for number, sentence in enumerate(proposal.sentences, start=1)
    ]
    sentences = tuple(
        _sentence(
            number,
            sentence,
            source,
            analysis,
            _warnings(proposal, number),
            _raised(tree, sentence, analysed),
        )
        for number, (sentence, source) in enumerate(
            zip(proposal.sentences, sourced, strict=True), start=1
        )
    )
    named = {source.node_id for found in sourced for source in found}
    below_only = tuple(
        BelowOnly(
            node_id,
            tree.node(node_id).question,
            changes[node_id],
            # 0: no sentence of the subject comes from this answer.
            set_aside_here(node_id, 0),
        )
        for node_id in drafts
        if node_id not in named
    )
    kept = tuple(kept_statements(tree, proposal))
    return StrengthScreen(
        theme_id=tree.theme_id,
        round=proposal.round + 1,
        subject=tree.root().question,
        sentences=sentences,
        below_only=below_only,
        spoken_answer=_spoken_answer(tree, proposal, kept),
        kept=kept,
        shown_before=sum(row.shown_before for row in left_out_below(tree, proposal)),
        next_options=next_options_of(tree),
        questions=tuple(proposal.expected_questions),
        not_yet=tuple(proposal.not_yet),
        against=frozenset(
            event_id
            for event_id, event in events.items()
            if event.direction == "contradicts"
        ),
    )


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
            proposal.spoken_kept.get(statement.text, statement.text),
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
            if change.change not in ("removed", "before")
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
    tree: QuestionTree, draft: AnswerDraft, left_out: Mapping[str, str]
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

    def written(kind: str, statement: AnswerStatement) -> ChangedBelow:
        # Said once, where the answer cites the result: no list repeats it.
        reasons = dict.fromkeys(
            left_out[cite] for cite in statement.cites if cite in left_out
        )
        return ChangedBelow(kind, statement, tuple(reasons))

    return (
        *(
            written("first" if change.first_answer else "added", statement)
            for statement in change.added
        ),
        *(
            part
            for pair in change.reworded
            for part in (
                ChangedBelow("before", pair.before),
                written("after", pair.after),
            )
        ),
        *(ChangedBelow("removed", statement) for statement in change.removed),
    )


def _content(events: Mapping[str, CitedEvent], event_id: str) -> str:
    event = events.get(event_id)
    return event.content if event else f"記録に見つからない {event_id}"


def _analysis(
    design_id: str,
    cites: list[str],
    notes: Mapping[str, DesignNote],
    events: Mapping[str, CitedEvent],
    *,
    has_verdict: bool,
    review_advised: bool,
    set_aside_at: int | None,
) -> AnalysisShown:
    note = notes.get(design_id)
    records = tuple(_content(events, cite) for cite in cites)
    if note is None:
        return AnalysisShown(
            design_id, "", records, (), 0, (), None, True, review_advised, None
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
    if (
        proposal is None
        or proposal.chosen is None
        or tree.current_round() != proposal.round + 1
    ):
        return None
    root = tree.root()
    current = root.current_answer()
    answer = tuple(current.statements) if current else ()
    chosen = proposal.chosen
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
            spoken.append(proposal.spoken_kept.get(statement.text, statement.text))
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


def heading(screen: StrengthScreen) -> str:
    return HEADING if screen.sentences else HEADING_BELOW_ONLY


def once_pasted(screen: StrengthScreen) -> str:
    return ONCE_PASTED if screen.sentences else ONCE_PASTED_BELOW_ONLY


def lead(screen: StrengthScreen) -> str:
    """What the analyst decides here, said before anything is laid out (ADR-0077)."""
    if not screen.sentences:
        return (
            "ここでは、今回の分析結果をもとに、論点への答えを更新します。"
            f"{SUBJECT}「{screen.subject}」への答えの文は、今回は変わりません。"
            "下の、論点の答えに書く文を確かめてください。"
            f"分析の結果そのものに気になる点があれば、「{SET_ASIDE}」を選んでください。"
        )
    return (
        f"ここでは、今回の分析結果をもとに、{SUBJECT}「{screen.subject}」への答えを更新します。"
        f"答えに足す文と書き換える文の案が、下に{len(screen.sentences)}つあります。"
        "それぞれについて、もとになった分析の結果を確かめて、顧客や読者にどこまで言い切れるかを決めてください。"
    )


def source_line(sentence: SentenceShown) -> str:
    """Which question, studied by which analyses, the sentence is written from."""
    designs = "、".join(f"分析 {a.design_id}" for a in sentence.analyses)
    nodes = "と".join(f"論点 {s.node_id}「{s.question}」" for s in sentence.sources)
    return f"{nodes}を調べた、{designs} の結果から書く文です。"


def change_line(sentence: SentenceShown) -> str:
    if sentence.replaces is None:
        return "答えに新しく足す文の案"
    return f"いまの答えの文「{sentence.replaces}」を、この文に書き換える案"


def raised_line(sentence: SentenceShown) -> str:
    """Why the sentence is offered again, and that it may be left unchosen."""
    return f"{sentence.raised}{RAISED_KEPT}"


def kept_summary(screen: StrengthScreen) -> str:
    return f"いまの答えのうち、今回は変えない文 {len(screen.kept)}つ"


def removed_line(text: str) -> str:
    """The line of the reply that takes the kept statement *text* out of the answer."""
    return f"{GATHERED_REMOVED}: 「{text}」"


def shown_before_line(screen: StrengthScreen) -> str:
    return (
        "前の回までの振り返りで確かめたうえで、"
        f"{SUBJECT}の答えのもとにしなかった分析結果が {screen.shown_before} 件あります。"
    )


def records_summary(analysis: AnalysisShown) -> str:
    return (
        "この文のもとになった分析の記録を読む"
        f"（分析 {analysis.design_id} の{len(analysis.records)}件）"
    )


def result_line(analysis: AnalysisShown, result: str) -> str:
    return f"分析 {analysis.design_id} の結果: {result}"


def other_metrics_line(analysis: AnalysisShown) -> str:
    return (
        f"分析 {analysis.design_id} のほかの指標 {analysis.other_metrics} 個は、"
        "分析ノートで見る。"
    )


def figure_line(figure: FigureShown) -> str:
    return (
        f"図 {figure.number}「{figure.title}」。"
        f"軸の説明: {figure.axes}。図の読み方: {figure.how_to_read}"
    )


def note_link(analysis: AnalysisShown) -> str:
    return f"分析 {analysis.design_id} の結果と図を、下の分析ノートで見る"


def verdict_line(analysis: AnalysisShown) -> str:
    """The verdict of a design that judges a hypothesis, next to the sentence that cites it."""
    return f"分析 {analysis.design_id} の判定: {analysis.verdict}"


def capped_line(analysis: AnalysisShown) -> str:
    """Why the sentence cannot be stated: its confirmation has no verdict."""
    stated = CHOICE_WORDS[StrengthChoice.stated]
    return (
        f"この文は「{stated}」を選べません。もとになった分析 {analysis.design_id} は"
        "仮説を検証する分析で、まだ支持とも棄却とも判定していないからです"
        + (f"（いまの判定: {analysis.verdict}）。" if analysis.verdict else "。")
    )


def set_aside_button(analysis: AnalysisShown) -> str:
    return f"分析 {analysis.design_id} の結果は、{SET_ASIDE}"


def set_aside_above(analysis: AnalysisShown) -> str:
    return (
        f"（分析 {analysis.design_id} の結果を今回使わないときは、"
        f"上の {analysis.set_aside_at} の文で選ぶ）"
    )


def set_aside_note(sentence: SentenceShown) -> str:
    """What happens to the sentence once an analysis it rests on is set aside."""
    kept = "いまの答えの文はそのまま残ります。" if sentence.replaces else ""
    return (
        "もとになった分析の結果を今回は使わないので、この文は答えに書きません。"
        f"{kept}その分析は、後から調べ足せます。"
    )


def proposed_line(sentence: SentenceShown, chosen: StrengthChoice) -> str:
    """The proposal from the records, read only after *chosen* was picked (ADR-0078 2)."""
    particle = "も" if chosen is sentence.proposed else "は"
    proposed = (
        f"分析の記録から見ると、エージェントの案{particle}"
        f"「{CHOICE_WORDS[sentence.proposed]}」です。"
    )
    # An item is said once on the line: a warning names what the reason would.
    if chosen is StrengthChoice.stated and sentence.warnings:
        return proposed + "".join(sentence.warnings)
    return f"{proposed}理由: {sentence.reason}"


def against_note(
    screen: StrengthScreen, statement: AnswerStatement, *, subject: bool
) -> str:
    """What is said after a statement that cites a result against its hypothesis.

    Empty for a caution, where such a result belongs, and for a statement that
    cites none (ADR-0076 3, 4). A statement that leaves the matter open does
    not say the result bears the answer out.
    """
    if statement.kind is StatementKind.weakening:
        return ""
    if screen.against.isdisjoint(statement.cites):
        return ""
    if statement.kind is StatementKind.undetermined:
        return f"（{AGAINST_THE_HYPOTHESIS}）"
    answer = f"{SUBJECT}の答え" if subject else "この論点の答え"
    return f"（{AGAINST_THE_HYPOTHESIS}。{answer}は支える）"


def _numbers(numbers: Iterable[int]) -> str:
    return "と".join(str(number) for number in numbers)


def not_yet_line(item: NotYet) -> str:
    return f"{item.text}（上の {_numbers(item.bears_on)} の文に関わる）"


def how_to_find_out_line(item: NotYet) -> str:
    return f"何を調べれば言えるようになるか: {item.how_to_find_out}"


def spoken_answer_lead(subject: str, *, on_page: bool) -> str:
    """What the spoken answer is made of. The page also says how its lines fill in."""
    return (
        f"{SUBJECT}「{subject}」について、これまでの結果を合わせると、"
        f"次のように話せます。{SPOKEN_ANSWER_FILLS if on_page else ''}"
        "新しいことは足していません。"
    )


def spoken_unpicked(number: int) -> str:
    return f"（上の {number} の文をどこまで言い切るか選ぶと、ここに入ります）"


def question_unpicked(question: ExpectedQuestion) -> str:
    return (
        f"上の {question.bears_on} の文をどこまで言い切るか選ぶと、"
        "ここに答えの案が出ます。"
    )


def below_summary(source: SourceShown) -> str:
    return (
        f"この文のもとになった、論点 {source.node_id} の答え"
        "（今回足す文と書き換える文）"
    )


def below_only_summary(screen: StrengthScreen) -> str:
    count = sum(len(below.changes) for below in screen.below_only)
    return f"{SUBJECT}の答えには文が無く、論点の答えにだけ書く文 {count}つ"


def below_only_line(below: BelowOnly) -> str:
    return f"論点 {below.node_id}「{below.question}」の答え"


def left_out_line(reason: str) -> str:
    """Why a result the answer below cites is not behind the answer to the subject."""
    return f"{SUBJECT}の答えのもとにしなかった理由: {reason}"


def gathered_head(screen: StrengthScreen) -> str:
    return (
        f"{screen.theme_id} の{SUBJECT}への答えを更新する案"
        f"（{reflection(screen.round)}）への返事"
    )


def statement_line(statement: AnswerStatement) -> str:
    """A statement as the page lists it: its kind, the analyst's mark, the text, its strength."""
    kind = KIND_WORDS[statement.kind][0]
    return f"{kind}{view_mark(statement)} {statement.text}{strength_mark(statement)}"


# The words only the chat says: the page takes the same choices by its buttons
# and its gathered text, which the chat cannot hold.
REPLY_HEAD = "返事は、次の形で書いてください。選んだ言葉だけを残します。"
REPLY_SET_ASIDE = (
    f"分析の結果に気になる点があり、{SET_ASIDE}ときは、次の行を足してください。"
    "その結果をもとにする文の行は要りません。"
)
REPLY_REVIEW = (
    "先にレビューを受けるときは、次の1行だけを返事に書いてください。"
    "答えは更新しません。"
)
REPLY_REMOVED = (
    "答えから外す文があれば、文ごとに次の形の行を足してください"
    "（例は、今回は変えない文の1つ目）。"
)
REPLY_VIEW = f"{VIEW_LABEL}を書くときは、次の行を足してください。"
REPLY_NEXT = (
    f"{NEXT_QUESTION_HEADING}を決めるときは、上の一覧から1つ選び、次の形の行を足してください。"
    f"足さなければ、{NOT_DECIDED}ことになります。"
)
ONCE_REPLIED = (
    "返事を受けたら、選んだ文ごとに、分析の記録から見たエージェントの案と、"
    "答えに書く文を出します。答えはまだ書きません。"
)
ONCE_REPLIED_BELOW_ONLY = (
    "返事を受けたら、論点への答えに書く文をもう一度確かめてもらいます。"
    "答えはまだ書きません。"
)
CHOSE = "選んだ言い方"
TO_WRITE_BELOW_ONLY = (
    "このとおりに論点への答えを書いてよければ、そう返事をください。"
    "直すときは、その行を書き直してください。"
)
REVIEW_HELD = (
    "レビューを受けるので、今回は答えを更新しません。"
    "どこまで言い切るかは、レビューの後にもう一度聞きます。"
)
TO_WRITE = (
    f"このとおりに{SUBJECT}への答えを書いてよければ、そう返事をください。"
    "選び直すときは、その文の行を書き直してください。"
)


def reply_choice_line(sentence: SentenceShown) -> str:
    """The line of the reply for *sentence*, offering what the page lets be pressed."""
    offered = " | ".join(
        CHOICE_WORDS[choice] for choice in StrengthChoice if sentence.can_choose(choice)
    )
    return f"{sentence.number} {GATHERED_SENTENCE}: {offered}"


def reply_set_aside_line(design_id: str) -> str:
    return f"{design_id} {GATHERED_SET_ASIDE}: {SET_ASIDE_WHY}"


def reply_review_line(design_id: str) -> str:
    return f"{design_id} {GATHERED_REVIEW}"


def reply_view_line() -> str:
    return f"{GATHERED_VIEW}: {VIEW_LABEL}"


def figure_ask(analysis: AnalysisShown, figure: FigureShown) -> str:
    """How to ask for a figure, by the first one the chat lists."""
    return (
        "図を見たいときは、分析と図の番号を書いてください"
        f"（例: 分析 {analysis.design_id} の図 {figure.number}）。"
        "その1枚だけを、この会話に送ります。"
    )


def before_sending(design_id: str, figure: FigureShown, path: str) -> str:
    """What is said before a figure is sent: which file, and who sees it."""
    return (
        f"分析 {design_id} の図 {figure.number}「{figure.title}」を、この会話に送ります。"
        f"ファイル: {path}。この会話を見られる人には、この図が見えます。"
    )


def chose_line(chosen: StrengthChoice) -> str:
    return f"{CHOSE}: {CHOICE_WORDS[chosen]}"


def next_option_line(option: NextOption) -> str:
    return f"{DECISION_LABELS[option.kind]}: {option.node_id} {option.question}"


def next_option_value(option: NextOption) -> str:
    """How the option is named in the reply: the kind and the question's id."""
    return f"{DECISION_LABELS[option.kind]} {option.node_id}"


def next_line(option: NextOption | None, why: str = "") -> str:
    """The line of the reply that holds the next decision, or that none is taken."""
    if option is None:
        return f"{GATHERED_NEXT}: {NOT_DECIDED}"
    return f"{GATHERED_NEXT}: {next_option_value(option)}{NEXT_WHY_OPEN}{why}{NEXT_WHY_CLOSE}"


def confirmed_lead(confirmed: ConfirmedScreen) -> str:
    """What the section kept after the confirmation is, and how long it stays."""
    return (
        f"{reflection(confirmed.round)}で確定した、{SUBJECT}「{confirmed.subject}」への答えを、"
        "顧客や読者に話すときの言い方です。次の振り返りで案を書くと、置き換わります。"
    )


def subject_answer_line(confirmed: ConfirmedScreen) -> str:
    held = confirmed.answer_round or confirmed.round
    return f"{SUBJECT}「{confirmed.subject}」への答え（{reflection(held)}）"


def changed_count_line(changed: ChangedCount) -> str:
    """An answer below by how many statements the round changed, and where to read it."""
    return (
        f"論点 {changed.node_id}「{changed.question}」の答え: 変わった文 {changed.count}つ。"
        f"論点ツリーのページの {changed.node_id} で読めます。"
    )


def said_less_answer(confirmed: ConfirmedScreen, said: SaidLess) -> str:
    """Which answer a statement said less strongly is in."""
    if said.node_id == confirmed.root_id:
        return f"{SUBJECT}の答え"
    return f"論点 {said.node_id} の答え"
