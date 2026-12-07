"""The delegation record of a theme: which judgments the analyst delegated (ADR-0085, ADR-0086).

``.insight/themes/{theme_id}_delegation.yaml`` holds it, beside the tree and
never inside it. A scope names the gates the dialogue agent answers for the
analyst and where that ends; what the chat said delegates nothing.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    model_validator,
)

from insight_blueprint.models.common import THEME_ID_PATTERN
from insight_blueprint.models.tree import QuestionTree, StatementKind


class DelegatedGate(StrEnum):
    """A judgment the analyst may delegate (ADR-0085 1).

    Every other judgment is asked whatever the scope says (ADR-0085 5), so it
    has no name here and no scope can hold it.
    """

    handover_check = "handover_check"
    endings = "endings"
    strength = "strength"
    next_question = "next_question"


def _since(written_at: datetime | None, started_at: datetime) -> bool:
    """Whether a record written at *written_at* came after the scope started.

    A record without a time, or with a time of no zone, was written by hand
    and cannot be compared: it counts as later, so the scope ends and the
    analyst is asked sooner instead of never.
    """
    return written_at is None or written_at.tzinfo is None or written_at > started_at


class UntilSubjectAnswered(BaseModel):
    """The scope ends once the answer to the subject leaves no sentence open."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["subject_answered"]

    def reached(self, tree: QuestionTree, started_at: datetime, now: datetime) -> bool:
        answer = tree.root().current_answer()
        return (
            answer is not None
            and _since(answer.created_at, started_at)
            and all(s.kind is not StatementKind.undetermined for s in answer.statements)
        )


class UntilRounds(BaseModel):
    """The scope ends after that many rounds: one tree decision closes a round."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["rounds"]
    # Strict: `true` or "2" would write a number of rounds the analyst never said.
    rounds: StrictInt = Field(ge=1)

    def reached(self, tree: QuestionTree, started_at: datetime, now: datetime) -> bool:
        made = [d for d in tree.decisions if _since(d.created_at, started_at)]
        return len(made) >= self.rounds


class UntilTime(BaseModel):
    """The scope ends at a time of day the analyst named."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["time"]
    at: AwareDatetime

    def reached(self, tree: QuestionTree, started_at: datetime, now: datetime) -> bool:
        return now >= self.at


Until = Annotated[
    UntilSubjectAnswered | UntilRounds | UntilTime, Field(discriminator="kind")
]


class DelegationState(StrEnum):
    """Whether a judgment is delegated now. Derived, never stored."""

    none = "none"
    active = "active"
    stopped = "stopped"
    finished = "finished"


class DelegationScope(BaseModel):
    """What the analyst delegated in one go, and where it ends (ADR-0085 1, 2)."""

    model_config = ConfigDict(extra="forbid")

    gates: list[DelegatedGate] = Field(min_length=1)
    until: Until
    started_at: AwareDatetime
    # Set when the analyst took the judgments back, or delegated anew.
    ended_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _check_scope(self) -> Self:
        for gate, count in Counter(self.gates).items():
            if count > 1:
                raise ValueError(f"gates: {gate.value} is named twice")
        if self.ended_at is not None and self.ended_at < self.started_at:
            raise ValueError("ended_at: a scope does not end before it started")
        return self

    def state(self, tree: QuestionTree, now: datetime) -> DelegationState:
        """Where the scope stands for *tree* at *now*."""
        if self.ended_at is not None:
            return DelegationState.stopped
        if self.until.reached(tree, self.started_at, now):
            return DelegationState.finished
        return DelegationState.active


class Delegation(BaseModel):
    """The delegation record of one theme. Aggregate root."""

    model_config = ConfigDict(extra="forbid")

    theme_id: str = Field(pattern=rf"^{THEME_ID_PATTERN.pattern}$")
    scopes: list[DelegationScope] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_scopes(self) -> Self:
        for before, after in zip(self.scopes, self.scopes[1:], strict=False):
            if before.ended_at is None:
                raise ValueError("scopes: only the last scope may be open")
            if after.started_at < before.ended_at:
                raise ValueError(
                    "scopes: a scope starts before the scope ahead of it ended"
                )
        return self

    def current(self) -> DelegationScope:
        """The scope last delegated: the only one that can be in force."""
        return self.scopes[-1]
