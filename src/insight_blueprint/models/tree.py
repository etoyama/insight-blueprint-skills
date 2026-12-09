"""Pydantic data models for the question tree of a theme (Epic 18, ADR-0024).

The canonical file is ``.insight/themes/{theme_id}_tree.yaml``. These models
hold every invariant one file can decide on its own. Unknown fields are
rejected so that a derived value such as progress cannot be stored by mistake.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from datetime import date, datetime
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from insight_blueprint.models.analysis_stage import SETTLED, AnalysisStage
from insight_blueprint.models.common import THEME_ID_PATTERN


def design_id_of(event_id: str) -> str:
    """The design whose journal holds the event ``{design_id}-E{nn}``."""
    return event_id.rpartition("-E")[0]


class AimKind(StrEnum):
    """Whether the root question serves a business decision or a research claim."""

    business = "business"
    research = "research"


class Progress(StrEnum):
    """How far the analysis of a node has come. Derived, never stored."""

    # Ordered from the nearest to the furthest: the page counts the furthest first.
    not_started = "not_started"
    investigating = "investigating"
    stopped = "stopped"
    analyzed = "analyzed"

    @classmethod
    def of(cls, stages: Iterable[AnalysisStage]) -> Progress:
        """Fold the analysis stages of the designs linked to a node (ADR-0061 7).

        A stopped analysis is not counted beside any other: a node is stopped
        only when every analysis on it was stopped.
        """
        found = set(stages)
        if not found:
            return cls.not_started
        if found == {AnalysisStage.stopped}:
            return cls.stopped
        if found <= SETTLED:
            return cls.analyzed
        return cls.investigating


class Aim(BaseModel):
    """What the root question is for.

    Business: who decides what. Research: who reads it and how far the claim
    reaches.
    """

    model_config = ConfigDict(extra="forbid")

    kind: AimKind
    decision_maker: str = ""
    decision: str = ""
    audience: str = ""
    claim_scope: str = ""

    @model_validator(mode="after")
    def _has_the_pair_of_its_kind(self) -> Self:
        if self.kind is AimKind.business:
            if not (self.decision_maker and self.decision):
                raise ValueError("a business aim needs decision_maker and decision")
        elif not (self.audience and self.claim_scope):
            raise ValueError("a research aim needs audience and claim_scope")
        return self


class RootRevision(BaseModel):
    """One version of the root question and its aim."""

    model_config = ConfigDict(extra="forbid")

    revision: int = Field(ge=1)
    question: str = Field(min_length=1)
    aim: Aim
    reason: str = ""
    created_at: datetime | None = None

    @model_validator(mode="after")
    def _later_revision_has_a_reason(self) -> Self:
        if self.revision > 1 and not self.reason:
            raise ValueError("reason: a root revision after the first needs a reason")
        return self


class StatementKind(StrEnum):
    """What one statement of an answer does."""

    claim = "claim"
    undetermined = "undetermined"
    weakening = "weakening"


class Strength(StrEnum):
    """How far the analyst chose to say a claim of the subject (ADR-0079).

    "Cannot say yet" is not a strength: such a sentence is an ``undetermined``
    statement.
    """

    stated = "stated"
    suggested = "suggested"


class AnswerStatement(BaseModel):
    """One sentence of an answer and the journal events it rests on."""

    model_config = ConfigDict(extra="forbid")

    kind: StatementKind
    text: str = Field(min_length=1)
    # The form of each cite is checked by QuestionTree, which knows the theme.
    cites: list[str] = Field(min_length=1)
    # The analyst's own words, which no agent rewords (ADR-0068). A marked
    # statement cites and is checked like any other.
    analyst_view: bool = False
    # What the analyst chose, not what the record supports. A statement saved
    # before the mark existed has none, and is never read as stated (ADR-0079 5).
    strength: Strength | None = None
    # The id of the delegated judgment that chose how far the sentence is said
    # (ADR-0086 5); None when the analyst chose. Only ``tree_io confirm`` writes
    # it, and QuestionTree checks its form with the theme.
    delegated: str | None = None

    @model_validator(mode="after")
    def _only_a_claim_has_a_strength(self) -> Self:
        if self.strength is not None and self.kind is not StatementKind.claim:
            raise ValueError(f"strength: a {self.kind.value} statement holds none")
        return self


class Answer(BaseModel):
    """One round of the current answer to a node. The last one is the current one."""

    model_config = ConfigDict(extra="forbid")

    round: int = Field(ge=1)
    root_revision: int = Field(ge=1)
    statements: list[AnswerStatement] = Field(min_length=1)
    created_at: datetime | None = None


class AnswerDraft(BaseModel):
    """The draft of the next answer to one node, as a caller of ``answer`` gives it.

    It holds nothing tree_io sets, and it is never stored as an answer.
    """

    model_config = ConfigDict(extra="forbid")

    node_id: str
    statements: list[AnswerStatement] = Field(min_length=1)


class NextCandidate(BaseModel):
    """What the analyst keeps about a node to ask a person next.

    The nodes worth asking about are derived (``QuestionTree.untouched_nodes``);
    this only holds the notes attached to one, and the answer that was heard.
    """

    model_config = ConfigDict(extra="forbid")

    ask: str = ""
    changes_if: str = ""
    known: str = ""
    answer: str = ""
    answered_by: str = ""
    answered_at: date | None = None

    @model_validator(mode="after")
    def _notes_hang_together(self) -> Self:
        if not (self.ask or self.changes_if or self.known):
            raise ValueError(
                "next_candidate: needs at least one of ask, changes_if, known"
            )
        if self.changes_if and not self.ask:
            raise ValueError("next_candidate: changes_if needs the ask it belongs to")
        heard = (self.answer, self.answered_by, self.answered_at)
        if any(heard) and not all(heard):
            raise ValueError(
                "next_candidate: answer, answered_by and answered_at are set together"
            )
        if self.answer and not self.ask:
            raise ValueError("next_candidate: an answer needs the ask it answers")
        return self


class QuestionNode(BaseModel):
    """One node of the tree: a question, and what answering it does for its parent."""

    model_config = ConfigDict(extra="forbid")

    id: str
    question: str = Field(min_length=1)
    parent_question_id: str | None = None
    contribution: str = ""
    origin_event_id: str | None = None
    design_ids: list[str] = Field(default_factory=list)
    answers: list[Answer] = Field(default_factory=list)
    next_candidate: NextCandidate | None = None

    @property
    def is_root(self) -> bool:
        return self.parent_question_id is None

    def current_answer(self) -> Answer | None:
        return self.answers[-1] if self.answers else None

    @model_validator(mode="after")
    def _check_node(self) -> Self:
        if not self.is_root and not self.contribution:
            raise ValueError(f"contribution: {self.id} has a parent and needs one")
        if len(set(self.design_ids)) != len(self.design_ids):
            raise ValueError(f"design_ids: {self.id} links the same design twice")
        rounds = [a.round for a in self.answers]
        if rounds != sorted(set(rounds)):
            raise ValueError(
                f"answers: rounds of {self.id} must increase, got {rounds}"
            )
        return self


class TreeDecisionKind(StrEnum):
    """What a tree decision decided.

    ``node_id`` is the node to investigate next, and for ``close`` the node
    where the investigation stopped. The kind says how ``node_id`` stands to
    the nodes of the decision before; the nodes handed over with it
    (``with_node_ids``) take no kind (ADR-0061 3).
    """

    start = "start"
    deepen = "deepen"
    return_ = "return"
    close = "close"


def _ancestors(parents: dict[str, str | None], node_id: str) -> Iterator[str]:
    """The parents of *node_id*, nearest first. Needs a tree without cycles."""
    parent = parents[node_id]
    while parent is not None:
        yield parent
        parent = parents[parent]


class TreeDecision(BaseModel):
    """One decision about where the investigation goes, and why."""

    model_config = ConfigDict(extra="forbid")

    round: int = Field(ge=0)
    kind: TreeDecisionKind
    node_id: str
    # The questions handed over together with node_id (ADR-0061 1). Empty for a
    # decision saved before, which is written back without the key.
    with_node_ids: list[str] = Field(default_factory=list)
    reason: str = Field(min_length=1)
    # The journal events the reason rests on; a reason may rest on none (ADR-0058).
    # The form of each cite is checked by QuestionTree, which knows the theme.
    cites: list[str] = Field(default_factory=list)
    # The id of the delegated judgment that made the decision (ADR-0086 5);
    # None when the analyst decided. Only ``tree_io decide`` writes it.
    delegated: str | None = None
    created_at: datetime | None = None

    @model_validator(mode="after")
    def _check_decision(self) -> Self:
        if self.kind is TreeDecisionKind.start and self.round != 0:
            raise ValueError("round: a start decision is taken at round 0")
        if len(set(self.cites)) != len(self.cites):
            raise ValueError("cites: a decision cites the same event twice")
        if self.kind is TreeDecisionKind.close and self.with_node_ids:
            raise ValueError(
                "with_node_ids: a close decision hands over no other question"
            )
        for node_id, count in Counter(self.with_node_ids).items():
            if count > 1:
                raise ValueError(f"with_node_ids: {node_id} is named twice")
        if self.node_id in self.with_node_ids:
            raise ValueError(
                f"with_node_ids: {self.node_id} is the node_id of the decision"
            )
        return self

    def node_ids(self) -> list[str]:
        """Every node the decision names: its own first, then those handed over."""
        return [self.node_id, *self.with_node_ids]


class QuestionTree(BaseModel):
    """The question tree of one theme. Aggregate root."""

    model_config = ConfigDict(extra="forbid")

    theme_id: str = Field(pattern=rf"^{THEME_ID_PATTERN.pattern}$")
    root_revisions: list[RootRevision] = Field(min_length=1)
    nodes: list[QuestionNode] = Field(min_length=1)
    decisions: list[TreeDecision] = Field(default_factory=list)

    def current_revision(self) -> RootRevision:
        return self.root_revisions[-1]

    def current_round(self) -> int:
        """The reflection round last written; a round numbers the whole tree."""
        return max((a.round for n in self.nodes for a in n.answers), default=0)

    def root(self) -> QuestionNode:
        return next(n for n in self.nodes if n.is_root)

    def children(self, node_id: str) -> list[QuestionNode]:
        """The nodes right under *node_id*, in the order the tree holds them."""
        return [n for n in self.nodes if n.parent_question_id == node_id]

    def walk(self) -> list[QuestionNode]:
        """Every node, depth first: each before its children, siblings in tree order."""
        ordered: list[QuestionNode] = []
        stack = [self.root()]
        while stack:
            node = stack.pop()
            ordered.append(node)
            stack.extend(reversed(self.children(node.id)))
        return ordered

    def ancestors(self, node_id: str) -> list[QuestionNode]:
        """The nodes above *node_id*, the nearest first."""
        return [self.node(a) for a in _ancestors(self._parent_map(), node_id)]

    def node(self, node_id: str) -> QuestionNode:
        for node in self.nodes:
            if node.id == node_id:
                return node
        raise ValueError(f"node '{node_id}' not found in the tree of {self.theme_id}")

    def marks(self) -> Iterator[tuple[str, str, TreeDecision | None]]:
        """Where each mark of a delegated judgment is, the judgment it names, and its decision.

        The statements of every round come first, in the order the tree holds
        them, then the decisions; the decision is None for a statement. The
        place is said as the check of the marks names it.
        """
        for node in self.nodes:
            for answer in node.answers:
                for position, statement in enumerate(answer.statements, start=1):
                    if statement.delegated is not None:
                        where = f"{node.id} round {answer.round} statement {position}"
                        yield where, statement.delegated, None
        for position, decision in enumerate(self.decisions, start=1):
            if decision.delegated is not None:
                yield f"decision {position}", decision.delegated, decision

    def designs_by_branch(self) -> dict[str, set[str]]:
        """For each node, the designs linked to it or to any node below it."""
        parents = self._parent_map()
        branch = {n.id: set(n.design_ids) for n in self.nodes}
        for node in self.nodes:
            for ancestor in _ancestors(parents, node.id):
                branch[ancestor].update(node.design_ids)
        return branch

    def linked_designs(self) -> set[str]:
        """Every design linked to some node of the tree."""
        return {design for node in self.nodes for design in node.design_ids}

    def designs_named_by(self, decision: TreeDecision) -> list[str]:
        """The designs linked to every question *decision* names, in its order.

        A design linked to two of the questions is one analysis, named once.
        """
        named = (self.node(n) for n in decision.node_ids())
        return list(dict.fromkeys(d for node in named for d in node.design_ids))

    def closed_with(self, decision: TreeDecision) -> list[str]:
        """The other questions the walk held when *decision* closed it.

        A close names one question (ADR-0061), and the walk it closes is the one
        the decision before it named: those questions stop with it. A close said
        again closes the same walk, so the closes before it are passed over.
        """
        at = next((i for i, d in enumerate(self.decisions) if d is decision), None)
        if at is None:
            raise ValueError("decision: not a decision of this tree")
        if decision.kind is not TreeDecisionKind.close:
            return []
        before = [
            d for d in self.decisions[:at] if d.kind is not TreeDecisionKind.close
        ]
        walk = before[-1].node_ids() if before else []
        return [node_id for node_id in walk if node_id != decision.node_id]

    def untouched_nodes(self) -> list[QuestionNode]:
        """The next candidates: no design is linked to the node or anything below it."""
        branch = self.designs_by_branch()
        return [n for n in self.nodes if not n.is_root and not branch[n.id]]

    def progress(self, stages: Mapping[str, AnalysisStage]) -> dict[str, Progress]:
        """The progress word of each node that has one, from the stage of each linked design.

        A node with no design of its own but one somewhere below it has no word:
        the page, ``tree_io progress`` and the report show the progress below it
        instead (ADR-0057). A node with no design on it or below it is not started.
        """
        branch = self.designs_by_branch()
        return {
            n.id: Progress.of(stages[d] for d in n.design_ids)
            for n in self.nodes
            if n.design_ids or not branch[n.id]
        }

    def progress_below(
        self, progress: Mapping[str, Progress]
    ) -> dict[str, Counter[Progress]]:
        """For each node, how many nodes at any depth below it have each word of *progress*."""
        parents = self._parent_map()
        below: dict[str, Counter[Progress]] = {n.id: Counter() for n in self.nodes}
        for node_id, word in progress.items():
            for ancestor in _ancestors(parents, node_id):
                below[ancestor][word] += 1
        return below

    def _parent_map(self) -> dict[str, str | None]:
        return {n.id: n.parent_question_id for n in self.nodes}

    def _is_within(self, node_id: str, branch_id: str) -> bool:
        return node_id == branch_id or branch_id in _ancestors(
            self._parent_map(), node_id
        )

    @model_validator(mode="after")
    def _check_tree(self) -> Self:
        self._check_revisions()
        self._check_node_ids()
        self._check_references()
        self._check_answer_revisions()
        self._check_strengths()
        self._check_marks()
        self._check_parents()
        # The decision checks walk parents, so they need _check_parents to have
        # ruled out cycles and missing parents first.
        self._check_decisions()
        if self.root().question != self.current_revision().question:
            raise ValueError(
                "the root question must equal the question of the current root revision"
            )
        return self

    def _check_revisions(self) -> None:
        numbers = [r.revision for r in self.root_revisions]
        if numbers != list(range(1, len(numbers) + 1)):
            raise ValueError(f"root_revisions must count up from 1, got {numbers}")

    def _check_node_ids(self) -> None:
        id_pattern = re.compile(rf"{re.escape(self.theme_id)}-Q\d{{2,}}")
        for node in self.nodes:
            if not id_pattern.fullmatch(node.id):
                raise ValueError(f"node id '{node.id}' must be {self.theme_id}-Q{{nn}}")
        duplicated = [i for i, c in Counter(n.id for n in self.nodes).items() if c > 1]
        if duplicated:
            raise ValueError(f"duplicated node id: {', '.join(duplicated)}")

    def _check_references(self) -> None:
        # A tree gathers the designs of its own theme, so an id of another
        # theme (or anything that is not a design id) is never a valid link.
        design_id = rf"{re.escape(self.theme_id)}-H\d+"
        design_pattern = re.compile(design_id)
        event_pattern = re.compile(rf"{design_id}-E\d+")
        for node in self.nodes:
            for linked in node.design_ids:
                if not design_pattern.fullmatch(linked):
                    raise ValueError(
                        f"{node.id}: design '{linked}' must be {self.theme_id}-H{{nn}}"
                    )
            origin = node.origin_event_id
            if origin is not None and not event_pattern.fullmatch(origin):
                raise ValueError(
                    f"{node.id}: origin_event_id '{origin}' must be "
                    f"{self.theme_id}-H{{nn}}-E{{nn}}"
                )
            for answer in node.answers:
                for statement in answer.statements:
                    self._check_cites(node.id, statement.cites, event_pattern)
        for position, decision in enumerate(self.decisions, start=1):
            self._check_cites(f"decision {position}", decision.cites, event_pattern)

    def _check_cites(
        self, where: str, cites: list[str], event_pattern: re.Pattern[str]
    ) -> None:
        for cite in cites:
            if not event_pattern.fullmatch(cite):
                raise ValueError(
                    f"{where}: cite '{cite}' must be {self.theme_id}-H{{nn}}-E{{nn}}"
                )

    def _check_answer_revisions(self) -> None:
        current = self.current_revision().revision
        for node in self.nodes:
            for answer in node.answers:
                if answer.root_revision > current:
                    raise ValueError(
                        f"{node.id}: answer round {answer.round} has root_revision "
                        f"{answer.root_revision}, but the current root revision "
                        f"is {current}"
                    )

    def _check_strengths(self) -> None:
        # The answer to a question below says what was found; how far it may be
        # said is chosen for the subject only (ADR-0079 10).
        for node in self.nodes:
            if node.is_root:
                continue
            for answer in node.answers:
                if any(s.strength is not None for s in answer.statements):
                    raise ValueError(
                        f"strength: {node.id} round {answer.round} holds one, "
                        "but only a claim of the root question does"
                    )

    def _check_marks(self) -> None:
        # Whether the judgment exists is read from the delegation record, which
        # this file does not hold (``tree_check.check_marks``).
        id_pattern = re.compile(rf"{re.escape(self.theme_id)}-J\d{{2,}}")

        def check(where: str, judgment_id: str | None) -> None:
            if judgment_id is not None and not id_pattern.fullmatch(judgment_id):
                raise ValueError(
                    f"delegated: {where} names '{judgment_id}', which must be "
                    f"{self.theme_id}-J{{nn}}"
                )

        for node in self.nodes:
            for answer in node.answers:
                for statement in answer.statements:
                    # Only the strength of the subject is a delegated gate.
                    if statement.delegated is not None and not node.is_root:
                        raise ValueError(
                            f"delegated: {node.id} round {answer.round} holds one, "
                            "but only a statement of the root question does"
                        )
                    check(f"{node.id} round {answer.round}", statement.delegated)
        for position, decision in enumerate(self.decisions, start=1):
            check(f"decision {position}", decision.delegated)

    def _check_decisions(self) -> None:
        node_ids = {n.id for n in self.nodes}
        for decision in self.decisions:
            for node_id in decision.node_ids():
                if node_id not in node_ids:
                    raise ValueError(f"decisions: node '{node_id}' is not in the tree")
        starts = sum(d.kind is TreeDecisionKind.start for d in self.decisions)
        if starts > 1:
            raise ValueError("decisions: a tree has at most one start decision")
        previous: TreeDecision | None = None
        for decision in self.decisions:
            self._check_decision_after(decision, previous)
            previous = decision

    def _check_decision_after(
        self, decision: TreeDecision, previous: TreeDecision | None
    ) -> None:
        kind = decision.kind
        if previous is None:
            if kind is not TreeDecisionKind.start:
                raise ValueError("decisions: the first decision must be a start")
            return
        if decision.round < previous.round:
            raise ValueError(
                f"decisions: rounds must not decrease, got {previous.round} "
                f"then {decision.round}"
            )
        if decision.round > self.current_round():
            raise ValueError(
                f"decisions: round {decision.round} is past the last reflection "
                f"round {self.current_round()}"
            )
        # The kind stands to every node the decision before named (ADR-0061 3).
        named = previous.node_ids()
        where = ", ".join(named)
        inside = any(self._is_within(decision.node_id, n) for n in named)
        if kind is TreeDecisionKind.deepen and not inside:
            raise ValueError(
                f"decisions: deepen goes to {where} or below, not {decision.node_id}"
            )
        if kind is TreeDecisionKind.return_ and inside:
            raise ValueError(
                f"decisions: return leaves {where}, but {decision.node_id} is inside it"
            )
        if kind is TreeDecisionKind.close and decision.node_id not in named:
            raise ValueError(
                f"decisions: close stops at {where}, not {decision.node_id}"
            )

    def _check_parents(self) -> None:
        parents = self._parent_map()
        roots = [i for i, p in parents.items() if p is None]
        if len(roots) != 1:
            raise ValueError(
                f"a tree has exactly one root question, got {len(roots)}: {roots}"
            )
        for node_id, parent in parents.items():
            if parent is not None and parent not in parents:
                raise ValueError(f"{node_id}: parent '{parent}' is not in the tree")
        for node_id in parents:
            seen = {node_id}
            parent = parents[node_id]
            while parent is not None:
                if parent in seen:
                    raise ValueError(f"cycle of parents through {node_id}")
                seen.add(parent)
                parent = parents[parent]
