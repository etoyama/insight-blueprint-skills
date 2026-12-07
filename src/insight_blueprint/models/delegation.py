"""The delegation record of a theme: which judgments the analyst delegated (ADR-0085, ADR-0086).

``.insight/themes/{theme_id}_delegation.yaml`` holds it, beside the tree and
never inside it. A scope names the gates the dialogue agent answers for the
analyst and where that ends; what the chat said delegates nothing. A scope
also holds the judgments answered under it, each with its reason, so the
analyst can trace later who decided and why.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    StrictInt,
    model_serializer,
    model_validator,
)

from insight_blueprint.models.common import THEME_ID_PATTERN
from insight_blueprint.models.tree import QuestionTree, StatementKind


class DelegatedGate(StrEnum):
    """A judgment the analyst may delegate (ADR-0085 1).

    Every other judgment is asked whatever the scope says (ADR-0085 5), so it
    has no name here and no scope can hold it. What a judgment of the gate
    names as its targets is on ``DelegatedJudgment``.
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


def _no_blank(where: str, texts: list[str]) -> None:
    if any(not text.strip() for text in texts):
        raise ValueError(f"{where}: none may be blank")


def _no_repeat(where: str, texts: list[str]) -> None:
    for text, count in Counter(texts).items():
        if count > 1:
            raise ValueError(f"{where}: '{text}' is named twice")


class JudgmentReason(BaseModel):
    """Why a delegated judgment came out as it did (ADR-0086 3).

    A judgment cannot be written without one: the analyst reads the problem,
    the options weighed and the criterion that decided, and follows the cites
    to the events behind them. The check that the numbers stated here are in
    the cited events is ``tree_check.check_reason``.
    """

    model_config = ConfigDict(extra="forbid")

    problem: str = Field(min_length=1)
    options: list[str] = Field(min_length=2)
    deciding_criterion: str = Field(min_length=1)
    # Ids of journal events; their form is checked with the theme (Delegation).
    cites: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_reason(self) -> Self:
        _no_blank("problem", [self.problem])
        _no_blank("deciding_criterion", [self.deciding_criterion])
        _no_blank("options", self.options)
        _no_repeat("options", self.options)
        _no_repeat("cites", self.cites)
        return self

    def texts(self) -> list[str]:
        """Every text that may state a number: the problem, the options, the criterion."""
        return [self.problem, *self.options, self.deciding_criterion]


class DelegatedJudgment(BaseModel):
    """One judgment the dialogue agent answered for the analyst, with its reason.

    ``targets`` name what the one judgment decided, so a bundle is one judgment
    with several targets. What a target is depends on the gate, and
    ``tree_io judge`` checks it against the tree:

    ==================  =========================================  =====================
    gate                a target is                                the mark sits on
    ==================  =========================================  =====================
    ``handover_check``  a design id linked in the tree             none
    ``endings``         a design id linked in the tree             the ``conclude`` or
                                                                   not-used-yet event
    ``strength``        the round the confirmation writes ("3"),   the statements written
                        exactly one past the last round            from the chosen variants
    ``next_question``   a node id of the tree                      the tree decision
    ==================  =========================================  =====================
    """

    model_config = ConfigDict(extra="forbid")

    id: str
    gate: DelegatedGate
    targets: list[str] = Field(min_length=1)
    reason: JudgmentReason
    created_at: AwareDatetime

    @model_validator(mode="after")
    def _check_targets(self) -> Self:
        _no_blank("targets", self.targets)
        _no_repeat("targets", self.targets)
        return self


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
    # The judgments answered under this scope, so each one's gate is checked
    # against the gates delegated in the same go.
    judgments: list[DelegatedJudgment] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_scope(self) -> Self:
        for gate, count in Counter(self.gates).items():
            if count > 1:
                raise ValueError(f"gates: {gate.value} is named twice")
        if self.ended_at is not None and self.ended_at < self.started_at:
            raise ValueError("ended_at: a scope does not end before it started")
        for judgment in self.judgments:
            if judgment.gate not in self.gates:
                raise ValueError(
                    f"judgments: {judgment.id} is of the gate {judgment.gate.value}, "
                    "which this scope did not delegate"
                )
        return self

    @model_serializer(mode="wrap")
    def _leave_out_no_judgments(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        # A scope that holds none is saved as it was before judgments existed.
        saved = handler(self)
        if not saved.get("judgments"):
            saved.pop("judgments", None)
        return saved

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
        self._check_judgments()
        return self

    def _check_judgments(self) -> None:
        id_pattern = re.compile(rf"{re.escape(self.theme_id)}-J\d{{2,}}")
        cite_pattern = re.compile(rf"{re.escape(self.theme_id)}-H\d+-E\d+")
        judgments = self.judgments()
        for judgment in judgments:
            if not id_pattern.fullmatch(judgment.id):
                raise ValueError(
                    f"judgments: id '{judgment.id}' must be {self.theme_id}-J{{nn}}"
                )
            for cite in judgment.reason.cites:
                if not cite_pattern.fullmatch(cite):
                    raise ValueError(
                        f"judgments: {judgment.id} cite '{cite}' must be "
                        f"{self.theme_id}-H{{nn}}-E{{nn}}"
                    )
        _no_repeat("judgments", [j.id for j in judgments])

    def current(self) -> DelegationScope:
        """The scope last delegated: the only one that can be in force."""
        return self.scopes[-1]

    def judgments(self) -> list[DelegatedJudgment]:
        """Every judgment of every scope, in the order they were written."""
        return [j for scope in self.scopes for j in scope.judgments]

    def judgment(self, judgment_id: str) -> DelegatedJudgment | None:
        return next((j for j in self.judgments() if j.id == judgment_id), None)
