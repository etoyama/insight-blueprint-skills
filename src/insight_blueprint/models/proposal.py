"""The proposal of a round: what the next answer to the subject may say (ADR-0081).

Written before the analyst chooses how far each sentence of the subject is
said, and never part of the tree: ``.insight/themes/{theme_id}_proposal.yaml``
holds it, the next round's proposal replaces it, and the tree reads without it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from enum import StrEnum
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from insight_blueprint.models.tree import (
    AnswerDraft,
    AnswerStatement,
    StatementKind,
    Strength,
    design_id_of,
)

# A line the screen shows: one of only spaces would leave an empty line there.
Shown = Annotated[str, StringConstraints(pattern=r"\S")]


class StrengthChoice(StrEnum):
    """What the analyst may choose for a sentence of the subject (ADR-0078 1).

    One more than ``Strength``: "cannot say yet" is chosen like the other two,
    and writes an ``undetermined`` statement, which holds no mark.
    """

    stated = "stated"
    suggested = "suggested"
    undetermined = "undetermined"

    def mark(self) -> Strength | None:
        """The mark the claims of this choice carry; None where it writes no claim."""
        return None if self is StrengthChoice.undetermined else Strength(self.value)


class StrengthVariant(BaseModel):
    """The statements one choice would write for a sentence."""

    model_config = ConfigDict(extra="forbid")

    choice: StrengthChoice
    statements: list[AnswerStatement] = Field(min_length=1)
    # How the statements are said to the customer. It cites what they cite, so
    # it holds no number of a record they leave out (ADR-0081 2).
    spoken: Shown

    def cites(self) -> list[str]:
        """Every event the statements cite, once each: what ``spoken`` rests on."""
        return list(dict.fromkeys(c for s in self.statements for c in s.cites))

    @model_validator(mode="after")
    def _statements_say_the_choice(self) -> Self:
        claims = [s for s in self.statements if s.kind is StatementKind.claim]
        mark = self.choice.mark()
        if mark is None:
            if claims:
                raise ValueError("choice: undetermined writes no claim")
            if not any(s.kind is StatementKind.undetermined for s in self.statements):
                raise ValueError(
                    "choice: undetermined writes an undetermined statement"
                )
            return self
        if not claims:
            raise ValueError(f"choice: {self.choice.value} writes a claim")
        if any(s.strength is not mark for s in claims):
            raise ValueError(
                f"choice: every claim of {self.choice.value} holds that strength"
            )
        return self


class RaisedKind(StrEnum):
    """Why a statement no new result bears on is offered for another look (ADR-0078 7)."""

    # The question it left open is analysed now: ``tree_io changes`` says which.
    analysed_since = "analysed_since"
    # It seems to say more than its records: a reading, so it is given its why.
    says_more = "says_more"


class RaisedFor(BaseModel):
    """Why a sentence rewrites a statement the round's results do not bear on."""

    model_config = ConfigDict(extra="forbid")

    kind: RaisedKind
    why: Shown | None = None

    @model_validator(mode="after")
    def _why_is_given_for_a_reading(self) -> Self:
        if self.kind is RaisedKind.says_more and self.why is None:
            raise ValueError("why: says_more needs why the statement seems to say more")
        if self.kind is RaisedKind.analysed_since and self.why is not None:
            raise ValueError(
                "why: analysed_since takes none, the command names the question"
            )
        return self


class ProposedSentence(BaseModel):
    """One sentence of the subject that changes in the round, choice by choice."""

    model_config = ConfigDict(extra="forbid")

    # The text of the statement of the current answer this one rewrites; None adds one.
    replaces: str | None = None
    variants: list[StrengthVariant] = Field(min_length=1)
    # What the records support, shown only once the analyst has chosen (ADR-0078 2).
    proposed_strength: StrengthChoice
    reason: str = Field(min_length=1)
    # Set on a sentence the analyst may leave unchosen: the statement it
    # rewrites then stays as it is (ADR-0078 15).
    raised_for: RaisedFor | None = None

    @model_validator(mode="after")
    def _check_variants(self) -> Self:
        for choice, count in Counter(v.choice for v in self.variants).items():
            if count > 1:
                raise ValueError(f"variants: {choice.value} is given twice")
        if self.variant(self.proposed_strength) is None:
            raise ValueError(
                f"proposed_strength: no variant writes {self.proposed_strength.value}"
            )
        if self.raised_for is not None and self.replaces is None:
            raise ValueError(
                "raised_for: only a sentence that rewrites a statement is raised"
            )
        return self

    def variant(self, choice: StrengthChoice) -> StrengthVariant | None:
        return next((v for v in self.variants if v.choice is choice), None)

    def design_ids(self) -> list[str]:
        """The designs any variant cites, in the order they are first cited.

        Read from the cites and never stored, so setting an analysis aside
        stops every sentence that rests on it.
        """
        return _designs_cited(s for v in self.variants for s in v.statements)


class ExpectedQuestion(BaseModel):
    """A question the customer may ask that is hard to answer (ADR-0081 4, 5)."""

    model_config = ConfigDict(extra="forbid")

    question: Shown
    # The number of the one sentence it bears on, from 1.
    bears_on: int = Field(ge=1)
    # The answer for each choice that sentence holds, made before one is chosen.
    answers: dict[StrengthChoice, Shown]
    cites: list[str] = Field(min_length=1)


class NotYet(BaseModel):
    """Something the results of the round cannot say yet (ADR-0081 4, 5)."""

    model_config = ConfigDict(extra="forbid")

    text: Shown
    how_to_find_out: Shown
    cites: list[str] = Field(min_length=1)
    # The numbers of the sentences it bears on, from 1.
    bears_on: list[int] = Field(min_length=1)


class SpokenKept(BaseModel):
    """How one statement of the subject no sentence rewrites is said (ADR-0081 9)."""

    model_config = ConfigDict(extra="forbid")

    # The text of the statement. Held as a value, never as a YAML key: a long
    # key with spaces is folded on writing, and the file no longer reads.
    text: str
    spoken: Shown


class RoundProposal(BaseModel):
    """The proposal of one round of a theme. Aggregate root."""

    model_config = ConfigDict(extra="forbid")

    theme_id: str
    # The last round the tree held when this was written: the decision of that
    # round is the one it answers, and the round it would write is the next.
    round: int = Field(ge=0)
    # How many decisions the tree held when this was written: the last of them
    # is the decision it answers. A confirmation that writes no answer leaves
    # the round where it was, so the round alone cannot tell (ADR-0078 10).
    decisions: int = Field(ge=0)
    # The answers to the questions below the subject, as ``tree_io answer`` takes them.
    answers: list[AnswerDraft] = Field(default_factory=list)
    # Empty when the round changes no sentence of the subject, and only answers below.
    sentences: list[ProposedSentence] = Field(default_factory=list)
    # Why each new result no sentence cites is left out, by its event id.
    left_out: dict[str, str] = Field(default_factory=dict)
    # The designs whose result is better reviewed before it is used (ADR-0078 16).
    review_advised: list[str] = Field(default_factory=list)
    # What the analyst chose for each sentence, in order, once the round is
    # confirmed; None in it is a sentence not written, as it rests on an
    # analysis whose result is not used yet. None before the confirmation.
    chosen: list[StrengthChoice | None] | None = None
    # How each statement of the subject no sentence rewrites is said to the
    # customer, one entry for each text (ADR-0081 9).
    spoken_kept: list[SpokenKept] = Field(default_factory=list)
    expected_questions: list[ExpectedQuestion] = Field(
        default_factory=list, max_length=5
    )
    not_yet: list[NotYet] = Field(default_factory=list)
    # The answer to the subject said in one go, written once the round is
    # confirmed and only when it passed the check (ADR-0081 10).
    joined: Shown | None = None

    @model_validator(mode="after")
    def _items_bear_on_its_sentences(self) -> Self:
        if not self.sentences and self.spoken_kept:
            raise ValueError(
                "spoken_kept: a proposal that changes no sentence of the subject "
                "holds nothing spoken"
            )
        texts = Counter(kept.text for kept in self.spoken_kept)
        for text, count in texts.items():
            if count > 1:
                raise ValueError(f"spoken_kept: {text!r} is given twice")
        for question in self.expected_questions:
            sentence = self._sentence(question.bears_on)
            if set(question.answers) != {v.choice for v in sentence.variants}:
                raise ValueError(
                    "answers: one for each choice sentence "
                    f"{question.bears_on} holds, and no other"
                )
        for item in self.not_yet:
            for number, count in Counter(item.bears_on).items():
                self._sentence(number)
                if count > 1:
                    raise ValueError(f"bears_on: sentence {number} is given twice")
        return self

    def _sentence(self, number: int) -> ProposedSentence:
        if not 1 <= number <= len(self.sentences):
            raise ValueError(f"bears_on: no sentence {number} in the proposal")
        return self.sentences[number - 1]

    @model_validator(mode="after")
    def _one_choice_for_each_sentence(self) -> Self:
        if not self.sentences and not self.answers:
            raise ValueError(
                "sentences: a proposal with no sentence and no answer below "
                "changes no answer"
            )
        if self.joined is not None and self.chosen is None:
            raise ValueError("joined: written only once the round is confirmed")
        if self.chosen is not None and len(self.chosen) != len(self.sentences):
            raise ValueError(
                f"chosen: one entry for each of the {len(self.sentences)} sentences"
            )
        return self

    @model_validator(mode="after")
    def _holds_no_mark_of_a_delegated_judgment(self) -> Self:
        # The confirmation writes the mark from a judgment on record (ADR-0086 5):
        # one planted here would be written to the tree with the variant.
        written = [s for a in self.answers for s in a.statements]
        written += [
            s
            for sentence in self.sentences
            for variant in sentence.variants
            for s in variant.statements
        ]
        if any(s.delegated is not None for s in written):
            raise ValueError(
                "delegated: a proposal holds no mark of a delegated judgment; "
                "it is written only by tree_io confirm"
            )
        return self

    def spoken_for(self, text: str) -> str | None:
        """How the kept statement *text* is said; None when it has no entry."""
        return next((k.spoken for k in self.spoken_kept if k.text == text), None)

    @property
    def writes_round(self) -> int:
        """The round its confirmation writes."""
        return self.round + 1

    def wrote_its_round(self, last_round: int) -> bool:
        """Whether it is confirmed and its round is *last_round*, the last the tree holds.

        A confirmation that writes nothing leaves the round where it was.
        """
        return self.chosen is not None and last_round == self.writes_round

    def confirmed_for(self, decisions: int) -> bool:
        """Whether this proposal is confirmed and answers the last of *decisions* decisions."""
        return self.chosen is not None and self.decisions == decisions

    def design_ids(self) -> list[str]:
        """Every design the proposal cites: those of its sentences first."""
        cited = [d for sentence in self.sentences for d in sentence.design_ids()]
        cited += _designs_cited(s for a in self.answers for s in a.statements)
        return list(dict.fromkeys(cited))


def _designs_cited(statements: Iterable[AnswerStatement]) -> list[str]:
    return list(dict.fromkeys(design_id_of(c) for s in statements for c in s.cites))
