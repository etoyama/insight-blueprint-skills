"""What the analyst reads before designs are handed over, and where they differ (ADR-0063).

The one place of the rule: the tree page marks the rows it names, and
``tree_io handover`` gives the same rows to the driver, which sums them up in
the chat (ADR-0063 5). Holds no markup and no word: a value is what the design
holds, and ``tree_words`` says it to the analyst.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum
from typing import NamedTuple

from insight_blueprint.models.analysis_stage import AnalysisStage
from insight_blueprint.models.design import (
    AnalysisDesign,
    DataScope,
    Metric,
    MetricTier,
)
from insight_blueprint.models.precheck import (
    FieldChange,
    PrecheckReading,
    SourceProbe,
    done_scope_changes,
    reading_of,
)
from insight_blueprint.models.tree import QuestionTree, TreeDecisionKind
from skills._shared.declared_words import NOT_DECLARED, declaration_lines, declares
from skills._shared.design_note_words import intent_word, statement_of, step_text


class HandoverRow(StrEnum):
    """A row of the check, in the order the analyst reads it (ADR-0063 2)."""

    intent = "intent"
    statement = "statement"  # the question of an exploration, else the hypothesis
    criterion = "criterion"
    population = "population"
    grain = "grain"
    denominator = "denominator"
    # The declaration of the invariants (Epic 41 US-3 AC 6), not compared:
    # how a design is checked differs by nature from one to the next.
    declared = "declared"
    sources = "sources"
    method = "method"
    metric = "metric"
    extraction = "extraction"
    chart = "chart"


# The rows of the data scope (ADR-0066): a design states all three or none.
SCOPE_ROWS = (HandoverRow.population, HandoverRow.grain, HandoverRow.denominator)

# The rows a mark compares between the designs (ADR-0063 4): what is counted,
# and from what. The other rows differ by nature from one design to the next.
COMPARED_ROWS = (*SCOPE_ROWS, HandoverRow.sources)

# The stages a design is read from before it is handed over.
READ_BEFORE_HANDOVER = frozenset({AnalysisStage.before_run})


class Absent(StrEnum):
    """Why a row has no value: the design does not write it, or has no such thing."""

    not_written = "not_written"
    # An exploration is not judged, so it has no criterion (ADR-0063 3).
    not_judged = "not_judged"


class AskWhy(StrEnum):
    """Why the analyst is asked about a design even when the check is delegated.

    Each is the key of ``tree_io handover`` that holds the detail.
    """

    # A review held it back (ADR-0088 2).
    left_for_analyst = "left_for_analyst"
    # A fix moved its scope, and fixing the scope is not delegated (ADR-0095 5).
    scope_changed = "scope_changed"


class ChartPlan(NamedTuple):
    """A chart as the design plans it; ``kind`` is its type, else its intent."""

    description: str
    kind: str
    x: str
    y: str


# A row's value: a text, the steps of the extraction, the charts, or why none.
Value = str | tuple[str, ...] | tuple[ChartPlan, ...] | Absent


def _steps(steps: object) -> tuple[str, ...] | Absent:
    if isinstance(steps, list) and steps:
        return tuple(step_text(s) for s in steps)
    # A query written as one text is still the query the analyst reads.
    if isinstance(steps, str) and steps:
        return (steps,)
    return Absent.not_written


def _criterion(design: AnalysisDesign, primary: list[Metric]) -> str | Absent:
    if not design.form().judges:
        return Absent.not_judged
    return (
        "、".join(m.comparison for m in primary if m.comparison) or Absent.not_written
    )


def _declared(scope: DataScope | None) -> tuple[str, ...] | Absent:
    # The lines of the analysis note: a key kept unread is named even when
    # nothing is declared, so a key spelt wrongly is seen before the hand-over.
    if scope is None or not (lines := declaration_lines(scope)):
        return Absent.not_written
    return lines if declares(scope) else (NOT_DECLARED, *lines)


def _values(design: AnalysisDesign) -> dict[HandoverRow, Value]:
    scope = design.data_scope
    methodology = design.methodology
    primary = [m for m in design.metrics if m.tier is MetricTier.primary]
    missing = Absent.not_written
    return {
        HandoverRow.intent: intent_word(design),
        HandoverRow.statement: statement_of(design)[0] or missing,
        HandoverRow.criterion: _criterion(design, primary),
        HandoverRow.population: scope.population if scope else missing,
        HandoverRow.grain: scope.grain if scope else missing,
        HandoverRow.denominator: scope.denominator if scope else missing,
        HandoverRow.declared: _declared(scope),
        # The ids the extraction names as {source:ID}; a set, so the order is not compared.
        HandoverRow.sources: "、".join(sorted(set(design.source_ids))) or missing,
        HandoverRow.method: (
            missing
            if methodology is None
            else methodology.method
            + (f"（{methodology.package}）" if methodology.package else "")
        ),
        HandoverRow.metric: "、".join(
            m.target + (f"（{m.aggregation}）" if m.aggregation else "")
            for m in primary
        )
        or missing,
        HandoverRow.extraction: _steps(
            (methodology.model_extra or {}).get("steps") if methodology else None
        ),
        HandoverRow.chart: tuple(
            ChartPlan(c.description, c.type or c.intent.value, c.x, c.y)
            for c in design.chart
        )
        or missing,
    }


@dataclass(frozen=True)
class HandoverDesign:
    """A design as the check lays it beside the others: one value a row.

    ``precheck`` is whether its precheck is done (Epic 40): the page and
    ``tree_io handover`` show the record only when it is, so what was checked
    and what was not never look alike.
    """

    id: str
    title: str
    values: Mapping[HandoverRow, Value]
    precheck: PrecheckReading = field(compare=False)
    # Why the analyst is asked about it whatever is delegated; empty, a
    # delegated check may judge it (``asked``).
    ask: tuple[AskWhy, ...] = field(default=(), compare=False)

    @classmethod
    def of(
        cls, design: AnalysisDesign, precheck: PrecheckReading | None = None
    ) -> HandoverDesign:
        """*design* as the check shows it; without *precheck*, it has no record."""
        reading = precheck or reading_of(
            design.id, design.model_dump(mode="json"), None
        )
        return cls(design.id, design.title, _values(design), reading)

    def asked(self, left: Collection[str], fixes_scope: bool) -> HandoverDesign:
        """This design with why the analyst is asked about it, the one place of the rule.

        *left* are the designs a review held back, and *fixes_scope* is whether
        fixing the scope is delegated now. The page and ``tree_io handover``
        read ``ask``; ``tree_io judge`` refuses at least these designs.
        """
        why = [AskWhy.left_for_analyst] if self.id in left else []
        if self.scope_changes and not fixes_scope:
            why.append(AskWhy.scope_changed)
        return replace(self, ask=tuple(why))

    @property
    def precheck_done(self) -> bool:
        return self.precheck.done is not None

    @property
    def scope_changes(self) -> list[FieldChange]:
        """The fixes that moved its scope, once its precheck is done; else none."""
        return done_scope_changes(self.precheck)

    @property
    def probed(self) -> list[SourceProbe]:
        """What the probe found of each source, once its precheck is done; else none."""
        done = self.precheck.done
        return list(done.probe.sources) if done else []

    @property
    def states_scope(self) -> bool:
        """Whether the design states its data scope, which a hand-over needs (ADR-0066 3)."""
        return all(self.values[row] is not Absent.not_written for row in SCOPE_ROWS)


def to_hand_over(tree: QuestionTree, stages: Mapping[str, AnalysisStage]) -> list[str]:
    """The designs to read before the hand-over, in the order of the last decision.

    Those linked to a question the last decision names, at a stage read before
    the hand-over. A close hands nothing over. A design linked to two of the
    questions is read once.
    """
    if not tree.decisions or tree.decisions[-1].kind is TreeDecisionKind.close:
        return []
    named = tree.designs_named_by(tree.decisions[-1])
    return [d for d in named if stages.get(d) in READ_BEFORE_HANDOVER]


def differing_rows(designs: Sequence[HandoverDesign]) -> tuple[HandoverRow, ...]:
    """The compared rows whose values are not the same in every design.

    The text is compared as written: the same meaning in other words differs
    (ADR-0063, Consequences).
    """
    return tuple(
        row for row in COMPARED_ROWS if len({d.values[row] for d in designs}) > 1
    )
