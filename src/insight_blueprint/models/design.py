"""Pydantic data models for analysis designs."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Any, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    StrictInt,
    StrictStr,
    field_validator,
    model_serializer,
    model_validator,
)

from insight_blueprint.models.common import now_jst


class DesignStatus(StrEnum):
    """Status of an analysis design."""

    in_review = "in_review"
    revision_requested = "revision_requested"
    analyzing = "analyzing"
    explored = "explored"
    supported = "supported"
    rejected = "rejected"
    inconclusive = "inconclusive"


# The statuses VALID_TRANSITIONS (validate.py) lets nothing follow. The one
# canonical set: premortem, the progress of a node and the walk all read it.
TERMINAL_STATUSES = frozenset(
    {
        DesignStatus.explored,
        DesignStatus.supported,
        DesignStatus.rejected,
        DesignStatus.inconclusive,
    }
)


class AnalysisIntent(StrEnum):
    """Intent of an analysis design.

    ``mixed`` is kept only so saved designs still read; it is read as a
    confirmation and cannot be chosen for a new design (ADR-0048).
    """

    exploratory = "exploratory"
    confirmatory = "confirmatory"
    mixed = "mixed"


class DesignForm(StrEnum):
    """The shape of a design, derived from its intent and fields. Never stored.

    A legacy exploration is an exploratory design that holds a hypothesis, as
    designs did before Epic 32; it is checked and moved like a confirmation
    (ADR-0049).
    """

    exploration = "exploration"
    confirmation = "confirmation"
    legacy_exploration = "legacy_exploration"

    @property
    def judges(self) -> bool:
        """Whether the form holds a hypothesis that a verdict answers.

        An exploration measures and answers its question; a legacy exploration
        holds a hypothesis like a confirmation (ADR-0048, ADR-0049).
        """
        return self is not DesignForm.exploration

    def allows(self, status: DesignStatus) -> bool:
        """Whether a design of this form may take *status*: every status before
        the end, and of the terminal ones only the conclusions of the form."""
        return status not in TERMINAL_STATUSES or status in CONCLUSIONS_OF[self]


_VERDICTS = TERMINAL_STATUSES - {DesignStatus.explored}

CONCLUSIONS_OF: dict[DesignForm, frozenset[DesignStatus]] = {
    form: _VERDICTS if form.judges else frozenset({DesignStatus.explored})
    for form in DesignForm
}


class VariableRole(StrEnum):
    """Causal role of an explanatory variable."""

    treatment = "treatment"
    confounder = "confounder"
    covariate = "covariate"
    instrumental = "instrumental"
    mediator = "mediator"


class MetricTier(StrEnum):
    """Priority tier of a verification metric."""

    primary = "primary"
    secondary = "secondary"
    guardrail = "guardrail"


class ChartIntent(StrEnum):
    """Analysis intent of a chart specification."""

    distribution = "distribution"
    correlation = "correlation"
    trend = "trend"
    comparison = "comparison"


class ExplanatoryVariable(BaseModel):
    """Schema for an explanatory variable with causal role."""

    model_config = ConfigDict(extra="allow")

    name: str
    description: str = ""
    role: VariableRole = VariableRole.covariate
    data_source: str = ""
    time_points: str = ""


class Metric(BaseModel):
    """Schema for a verification metric with priority tier."""

    model_config = ConfigDict(extra="allow")

    target: str
    tier: MetricTier = MetricTier.primary
    data_source: dict = Field(default_factory=dict)
    grouping: list = Field(default_factory=list)
    filter: str = ""
    aggregation: str = ""
    comparison: str = ""


class ChartSpec(BaseModel):
    """Schema for a chart specification with analysis intent."""

    model_config = ConfigDict(extra="allow")

    intent: ChartIntent
    type: str = ""
    description: str = ""
    x: str = ""
    y: str = ""

    @model_validator(mode="before")
    @classmethod
    def _infer_intent_from_type(cls, data: Any) -> Any:
        """Backward compat: infer intent from type when intent is missing."""
        if isinstance(data, dict) and "intent" not in data:
            chart_type = data.get("type", "")
            type_to_intent = {
                "scatter": "correlation",
                "heatmap": "correlation",
                "bar": "comparison",
                "table": "comparison",
                "histogram": "distribution",
                "box": "distribution",
                "line": "trend",
                "area": "trend",
            }
            data["intent"] = type_to_intent.get(chart_type, "distribution")
        return data


class Methodology(BaseModel):
    """Schema for analysis methodology and package."""

    model_config = ConfigDict(extra="allow")

    method: str = Field(min_length=1)
    package: str = ""
    reason: str = ""


class DecisionContext(BaseModel):
    """Who decides what on the strength of this analysis (ADR-0014).

    Both sides are required so a design never carries a decision without its
    decision maker, or the other way round.
    """

    model_config = ConfigDict(extra="allow")

    decision_maker: str = Field(min_length=1)
    decision: str = Field(min_length=1)


# A number a rule compares against: a real one (no bool, NaN or inf).
_Number = Annotated[float, Field(strict=True, allow_inf_nan=False)]
_Share = Annotated[float, Field(strict=True, ge=0, le=1, allow_inf_nan=False)]


class ExpectedCount(BaseModel):
    """How many rows the denominator should hold, and how far off is allowed.

    *tolerance* is a share of *expected* and has no default: a count with no
    stated slack would be read as either exact or loose, and the analyst
    should say which (ADR-0101).
    """

    model_config = ConfigDict(extra="forbid")

    expected: Annotated[StrictInt, Field(ge=0)]
    tolerance: _Share


class ValueRange(BaseModel):
    """The values a column may take; an open end is left out."""

    model_config = ConfigDict(extra="forbid")

    min: _Number | None = None
    max: _Number | None = None

    @model_validator(mode="after")
    def _bounds_something_in_order(self) -> Self:
        if self.min is None and self.max is None:
            raise ValueError("a range needs min or max, or both")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"min {self.min} is above max {self.max}")
        return self


# The keys a machine reads, beyond the three sentences. A design that leaves
# one out is written back without it, so the digests of a saved design stay
# what they were (ADR-0101).
DECLARED_KEYS = (
    "grain_keys",
    "denominator_count",
    "period_column",
    "period_start",
    "period_end",
    "ranges",
    "max_dropped_share",
)


class DataScope(BaseModel):
    """What one analysis counts: its population, grain and denominator (ADR-0066).

    All three are written as sentences and none is blank, so a design never
    names a population without the unit it counts it in. An analysis that
    measures no share says in its denominator that it has none.

    The keys of ``DECLARED_KEYS`` are optional and say the same things in a
    form a machine reads: ``period`` stays a sentence (ADR-0101).
    """

    # Like the other parts of a design, a field this plugin does not know yet
    # is kept rather than refused, so a newer plugin's record still reads.
    model_config = ConfigDict(extra="allow")

    population: str
    grain: str
    denominator: str
    grain_keys: list[StrictStr] | None = None
    denominator_count: ExpectedCount | None = None
    period_column: StrictStr | None = None
    period_start: date | None = None
    period_end: date | None = None
    ranges: dict[StrictStr, ValueRange] | None = None
    max_dropped_share: _Share | None = None

    @field_validator("population", "grain", "denominator")
    @classmethod
    def _written(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("a data scope needs it written")
        return value

    @field_validator("grain_keys")
    @classmethod
    def _keys_are_named_once(cls, keys: list[str] | None) -> list[str] | None:
        if keys is None:
            return keys
        if not keys:
            raise ValueError("grain_keys: name at least one column")
        if any(not key.strip() for key in keys):
            raise ValueError("grain_keys: a column is named by a non-blank text")
        if len(set(keys)) != len(keys):
            raise ValueError("grain_keys: a column is named once")
        return keys

    @field_validator("period_column")
    @classmethod
    def _column_is_named(cls, column: str | None) -> str | None:
        if column is not None and not column.strip():
            raise ValueError("period_column: name a column")
        return column

    @field_validator("ranges")
    @classmethod
    def _ranges_name_their_columns(
        cls, ranges: dict[str, ValueRange] | None
    ) -> dict[str, ValueRange] | None:
        if ranges is None:
            return ranges
        if not ranges:
            raise ValueError("ranges: give at least one column")
        if any(not column.strip() for column in ranges):
            raise ValueError("ranges: a column is named by a non-blank text")
        return ranges

    @model_validator(mode="after")
    def _period_has_a_column_and_an_end(self) -> Self:
        bounded = self.period_start is not None or self.period_end is not None
        if bounded and self.period_column is None:
            raise ValueError("period_column: period_start and period_end need it")
        if self.period_column is not None and not bounded:
            raise ValueError("period_start or period_end: period_column needs one")
        if (
            self.period_start is not None
            and self.period_end is not None
            and self.period_start > self.period_end
        ):
            raise ValueError("period_start: it is after period_end")
        return self

    @model_serializer(mode="wrap")
    def _leave_out_the_keys_not_declared(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        data = handler(self)
        for name in DECLARED_KEYS:
            if data.get(name, "") is None:
                del data[name]
        return data


class AnalysisDesign(BaseModel):
    """Analysis design document for hypothesis-driven EDA."""

    model_config = ConfigDict(extra="allow")

    id: str
    theme_id: str = "DEFAULT"
    title: str
    # An exploration holds its question, a confirmation its hypothesis; a field
    # the form does not hold stays None and is not written (ADR-0048).
    exploration_question: str | None = None
    exploration_background: str | None = None
    hypothesis_statement: str | None = None
    hypothesis_background: str | None = None
    status: DesignStatus = DesignStatus.in_review
    analysis_intent: AnalysisIntent = AnalysisIntent.confirmatory
    parent_id: str | None = None
    metrics: list[Metric] = Field(default_factory=list)
    explanatory: list[ExplanatoryVariable] = Field(default_factory=list)
    chart: list[ChartSpec] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    next_action: dict | None = None
    referenced_knowledge: dict[str, list[str]] = Field(default_factory=dict)
    methodology: Methodology | None = None
    decision_context: DecisionContext | None = None
    # Optional; a design saved before Epic 35 has none and is written back
    # without the field (ADR-0066).
    data_scope: DataScope | None = None
    # Written once, when the design first enters analyzing or a conclusion, and
    # kept through a review of the result. A design saved before Epic 33 has
    # none and is read by its status (ADR-0053).
    analysis_started_at: datetime | None = None
    created_at: datetime = Field(default_factory=now_jst)
    updated_at: datetime = Field(default_factory=now_jst)

    @model_validator(mode="before")
    @classmethod
    def _migrate_metrics(cls, data: Any) -> Any:
        """Convert legacy metrics formats to list[Metric]."""
        if isinstance(data, dict) and "metrics" in data:
            m = data["metrics"]
            if m is None:
                data["metrics"] = []
            elif isinstance(m, dict):
                if not m:  # empty dict {}
                    data["metrics"] = []
                elif "target" in m:  # single metric dict
                    data["metrics"] = [m]
                # else: unexpected dict structure -> let Pydantic validate
        return data

    @model_validator(mode="after")
    def _holds_the_fields_of_its_form(self) -> Self:
        """The fields tell the form, and the form decides what else is held.

        This is the check of reading: it lets a legacy exploration and a mixed
        design through. Refusing them for a new design is validate.py's
        ``validate_creation`` (ADR-0049).
        """
        asks = self.exploration_question is not None
        claims = self.hypothesis_statement is not None
        if asks == claims:
            held = "both" if asks else "neither"
            raise ValueError(
                "a design holds either exploration_question (an exploration) or "
                f"hypothesis_statement (a confirmation), not {held}"
            )
        if not asks:
            self._holds_a_hypothesis()
        elif self.analysis_intent is not AnalysisIntent.exploratory:
            raise ValueError(
                f"exploration_question belongs to an exploratory design, "
                f"not a {self.analysis_intent.value} one"
            )
        else:
            self._holds_a_question()
        return self._ends_as_its_form_does()

    def _ends_as_its_form_does(self) -> Self:
        if not self.form().allows(self.status):
            ends = ", ".join(sorted(s.value for s in CONCLUSIONS_OF[self.form()]))
            raise ValueError(
                f"status: a design of the {self.form().value} form ends as "
                f"{ends}, not {self.status.value}"
            )
        return self

    def _holds_a_question(self) -> None:
        for name in ("exploration_question", "exploration_background"):
            if not (getattr(self, name) or "").strip():
                raise ValueError(f"{name}: an exploration needs it written")
        for name in ("hypothesis_background", "next_action"):
            if getattr(self, name) is not None:
                raise ValueError(
                    f"{name}: an exploration measures and answers its question, "
                    "so it holds no hypothesis and nothing that waits on a verdict"
                )

    def _holds_a_hypothesis(self) -> None:
        if self.hypothesis_background is None:
            raise ValueError("hypothesis_background: a hypothesis needs its background")
        if self.exploration_background is not None:
            raise ValueError(
                "exploration_background: a design with a hypothesis holds no "
                "exploration fields"
            )

    @model_serializer(mode="wrap")
    def _leave_out_the_fields_of_the_other_form(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, Any]:
        data = handler(self)
        for name in _LEFT_OUT_WHEN_NONE:
            if data.get(name, "") is None:
                del data[name]
        return data

    def form(self) -> DesignForm:
        """The form this design takes (ADR-0048, ADR-0049)."""
        if self.analysis_intent is not AnalysisIntent.exploratory:
            return DesignForm.confirmation
        if self.exploration_question is not None:
            return DesignForm.exploration
        return DesignForm.legacy_exploration


_FORM_FIELDS = (
    "exploration_question",
    "exploration_background",
    "hypothesis_statement",
    "hypothesis_background",
)
# Fields a design without them is written back without, so a saved design
# keeps its shape (ADR-0048, ADR-0053, ADR-0066).
_LEFT_OUT_WHEN_NONE = (*_FORM_FIELDS, "analysis_started_at", "data_scope")
