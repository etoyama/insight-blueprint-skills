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
from insight_blueprint.models.precheck import FieldChange
from insight_blueprint.models.tree import QuestionTree, StatementKind


class DelegatedGate(StrEnum):
    """A judgment the analyst may delegate (ADR-0085 1).

    Every other judgment is asked whatever the scope says (ADR-0085 5), so it
    has no name here and no scope can hold it. What a judgment of the gate
    names as its targets is on ``DelegatedJudgment``.

    ``scope_fix`` is no gate of its own: it widens ``handover_check`` to the
    designs whose scope a fix moved to fit the data, so it is delegated only
    beside it and no judgment is of it (ADR-0095 4).
    """

    handover_check = "handover_check"
    scope_fix = "scope_fix"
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


class CheckKind(StrEnum):
    """What an agent that did not write it reviewed, before a judgment was written."""

    # The designs, before they are handed over (ADR-0088).
    design_review = "design_review"
    # The result of an analysis, before it ends (ADR-0089).
    result_review = "result_review"
    # The draft of the answer to the subject, before its strength is chosen (US-5 AC 2).
    hole_hunt = "hole_hunt"


class Counted(StrEnum):
    """What an analysis counts: a point on one of these holds the judgment back.

    Only these were chosen (ADR-0088 2, ADR-0089 2): a wrong one changes what
    every number of the analysis means, so the analyst reads it on return.
    ``scope`` is a point of a review of designs alone: the period or the
    population of the design no longer answers its question (ADR-0095 6).
    """

    denominator = "denominator"
    grain = "grain"
    primary_metric = "primary_metric"
    scope = "scope"


# The kind of check each gate takes; a gate missing here takes none.
_CHECK_OF_GATE: dict[DelegatedGate, CheckKind] = {
    DelegatedGate.handover_check: CheckKind.design_review,
    DelegatedGate.endings: CheckKind.result_review,
    DelegatedGate.strength: CheckKind.hole_hunt,
}
# The gates whose every target is checked before the judgment is written.
_CHECKED_FIRST = (DelegatedGate.handover_check, DelegatedGate.strength)


class CheckPoint(BaseModel):
    """One point a review found, and what of the counting it touches (none: empty)."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1)
    touches: list[Counted] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_point(self) -> Self:
        _no_blank("text", [self.text])
        return self


class JudgmentCheck(BaseModel):
    """The review of one target of a judgment, by an agent that did not write it.

    The reviewer writes the points and what each touches; whether the check
    passed is read from them, never written, so no sentence decides it. A hole
    in a draft (another reading of the evidence, a sentence past it) touches
    nothing counted, so any hole fails the hunt; a hunt with no point found none.
    """

    model_config = ConfigDict(extra="forbid")

    kind: CheckKind
    target: str = Field(min_length=1)
    points: list[CheckPoint] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_holes(self) -> Self:
        if self.kind is CheckKind.hole_hunt and any(p.touches for p in self.points):
            raise ValueError("points: a hole of a hole_hunt touches nothing counted")
        if self.kind is not CheckKind.design_review and any(
            Counted.scope in p.touches for p in self.points
        ):
            raise ValueError(
                "points: only a design_review touches the scope: the period or "
                "the population of a design no longer answers its question"
            )
        return self

    @property
    def passed(self) -> bool:
        if self.kind is CheckKind.hole_hunt:
            return not self.points
        return not any(point.touches for point in self.points)


class ScopeChanged(BaseModel):
    """The fixes that moved the scope of one design a judgment handed over (ADR-0095 6).

    ``tree_io judge`` reads them from the precheck of the design when it writes
    the judgment, so the values before and after stay with it.
    """

    model_config = ConfigDict(extra="forbid")

    target: str = Field(min_length=1)
    changes: list[FieldChange] = Field(min_length=1)


class DelegatedJudgment(BaseModel):
    """One judgment the dialogue agent answered for the analyst, with its reason.

    ``targets`` name what the one judgment decided, so a bundle is one judgment
    with several targets. What a target is depends on the gate, and
    ``tree_io judge`` checks it against the tree:

    ==================  =========================================  =====================
    gate                a target is                                the mark sits on
    ==================  =========================================  =====================
    ``handover_check``  a design id linked in the tree             none
    ``scope_fix``       nothing: no judgment is of it              —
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
    # The reviews of the targets, written with the judgment (ADR-0088 5).
    checks: list[JudgmentCheck] = Field(default_factory=list)
    # The targets whose scope a fix moved, each with those fixes (ADR-0095 6).
    scope_changes: list[ScopeChanged] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_targets(self) -> Self:
        if self.gate is DelegatedGate.scope_fix:
            raise ValueError(
                "gate: no judgment is of scope_fix: it widens the judgment of "
                "handover_check"
            )
        _no_blank("targets", self.targets)
        _no_repeat("targets", self.targets)
        self._check_checks()
        self._check_scope_changes()
        return self

    def _check_scope_changes(self) -> None:
        if self.scope_changes and self.gate is not DelegatedGate.handover_check:
            raise ValueError(
                "scope_changes: only a judgment of handover_check holds them"
            )
        for changed in self.scope_changes:
            if changed.target not in self.targets:
                raise ValueError(
                    f"scope_changes: {changed.target} is not a target of {self.id}"
                )
        _no_repeat("scope_changes", [c.target for c in self.scope_changes])

    def _check_checks(self) -> None:
        kind = _CHECK_OF_GATE.get(self.gate)
        for check in self.checks:
            if check.kind is not kind:
                raise ValueError(
                    f"checks: a {check.kind.value} is not a check of the gate "
                    f"{self.gate.value}"
                )
            if check.target not in self.targets:
                raise ValueError(f"checks: {check.target} is not a target of {self.id}")
        _no_repeat("checks", [check.target for check in self.checks])
        if self.gate in _CHECKED_FIRST and kind is not None:
            # ADR-0088 1: a design is handed over only after a review; US-5 AC 2:
            # a strength is chosen only after the draft was read for holes.
            for target in self.targets:
                if self.check_of(target) is None:
                    raise ValueError(
                        f"checks: {target} is judged only after a {kind.value}"
                    )

    def check_of(self, target: str) -> JudgmentCheck | None:
        """The check of *target*; None when it was not reviewed."""
        return next((c for c in self.checks if c.target == target), None)

    @model_serializer(mode="wrap")
    def _leave_out_no_checks(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        # A judgment that holds none is saved as it was before they existed.
        saved = handler(self)
        for key in ("checks", "scope_changes"):
            if not saved.get(key):
                saved.pop(key, None)
        return saved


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
        if not self.fixes_scope <= (DelegatedGate.handover_check in self.gates):
            raise ValueError(
                "gates: scope_fix is delegated only with handover_check, the "
                "check it widens"
            )
        for judgment in self.judgments:
            if judgment.scope_changes and not self.fixes_scope:
                raise ValueError(
                    f"judgments: {judgment.id} handed over a design whose scope "
                    "changed, and this scope did not delegate scope_fix"
                )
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

    @property
    def fixes_scope(self) -> bool:
        """Whether the analyst delegated fixing the scope to fit the data (ADR-0095 4)."""
        return DelegatedGate.scope_fix in self.gates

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

    def still_held(self, judgment: DelegatedJudgment) -> bool:
        """Whether a check of *judgment* failed and no later judgment settled it (US-5 AC 3).

        A later judgment of the same gate whose check of the same target passed
        settles that target: the analyst no longer reads it first on return.
        """
        judgments = self.judgments()
        later = judgments[judgments.index(judgment) + 1 :]
        return any(
            not any(
                j.gate is judgment.gate
                and (passed := j.check_of(check.target)) is not None
                and passed.passed
                for j in later
            )
            for check in judgment.checks
            if not check.passed
        )

    def ended_again(self, judgment: DelegatedJudgment, design_id: str) -> bool:
        """Whether a later judgment of the gate of *judgment* names *design_id* (ADR-0103 5).

        An analysis *judgment* set aside is answered again by it: the later
        judgment is read instead, as ``still_held`` folds a check a later one
        settled. Another target of a bundle does not answer it.
        """
        judgments = self.judgments()
        later = judgments[judgments.index(judgment) + 1 :]
        return any(j.gate is judgment.gate and design_id in j.targets for j in later)

    def left_for_analyst(self, design_id: str) -> bool:
        """Whether the last check before handing over *design_id* held it back (ADR-0088 2).

        Whatever is delegated now: the analyst reads what an agent's review
        held back before it is handed over.
        """
        checks = [
            check
            for judgment in self.judgments()
            if judgment.gate is DelegatedGate.handover_check
            and (check := judgment.check_of(design_id)) is not None
        ]
        return bool(checks) and not checks[-1].passed
