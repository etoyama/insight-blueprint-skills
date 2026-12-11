"""Check the current answers of a question tree against the journal (Epic 18, ADR-0025).

An answer may only state a number that a cited journal event records, and may
only cite events that exist. A tree decision that cites is held to the same
rules (Epic 34, ADR-0058). Every mark of a delegated judgment is reconciled
with the delegation record (Epic 39, ADR-0086 6). This module only reads: it
never writes the tree.

Usage from a skill (CLI):
    tree_check --theme LIB [--base-dir .insight]

Exit 0: no violation. Exit 1: violations found. Exit 2: the check could not run.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Literal

from insight_blueprint.models.delegation import DelegatedGate, JudgmentReason
from insight_blueprint.models.design import AnalysisDesign, DesignStatus
from insight_blueprint.models.journal import marks_held
from insight_blueprint.models.tree import (
    AnswerStatement,
    QuestionTree,
    Strength,
    design_id_of,
)
from skills._shared.design_io import DEFAULT_BASE_DIR, load_design, resolve_base_dir
from skills._shared.design_journal import journal_events
from skills._shared.tree_delegation import load_delegation
from skills._shared.tree_words import REFLECTION_NAMED, REFLECTION_OF_N

# The dashes and triangles writers use for "down" all read as one minus: a
# glyph left out passes as an unsigned number. The wave dash is left out
# on purpose, since it only ever writes a range.
_MINUS = "-‐‒–—―−▲△▼▽"
# A sign right after an ASCII letter or digit is the hyphen of a range (10-20),
# a date or an id (A-3), not a sign. Spaces may part the sign from its digits.
_NUMBER = re.compile(
    rf"(?:(?<![0-9A-Za-z])(?P<sign>[{_MINUS}+])\s*)?"
    r"(?P<digits>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
)

Sign = Literal["", "+", "-"]


@dataclass(frozen=True)
class Number:
    """Two numbers are the same when sign and value agree, however they are spelled."""

    token: str = field(compare=False)
    sign: Sign
    value: Decimal  # the magnitude; the direction is in sign


def numbers_in(text: str) -> list[Number]:
    """Numbers in *text*, compared by sign and value: unit and spelling do not count.

    A converted or rounded value is a different number, so an answer cannot pass
    by computing one. A written sign is part of the number: the direction of a
    change is a claim, so "-3.2" passes only when a record wrote it with a minus.
    """
    return [
        _number_of(m) for m in _NUMBER.finditer(unicodedata.normalize("NFKC", text))
    ]


def _number_of(match: re.Match[str]) -> Number:
    return Number(
        match.group(),
        _sign_of(match.group("sign")),
        Decimal(match.group("digits").replace(",", "")),
    )


def _counted_in(tree: QuestionTree) -> Callable[[str], list[Number]]:
    """What reads the numbers of a text the way ``numbers_in`` does, less the names of *tree*.

    An id of a node, of a design linked to a node or of an event of such a
    design, and the N of "N回目の振り返り" up to the current round, name the
    tree, not a result. An id the tree does not hold and a round not yet taken
    are left in: their digits are a claim like any other number (ADR-0065).
    An event id is a name even when no such event is recorded: the cites, not
    the text, are what must exist.

    A number is left out only when the whole of it is a name. Its digits must
    lie inside an id, or be exactly the N of a round: the 1.2 of "1.2回目" and
    the 02.7 of "LIB-Q02.7" are numbers that only touch a name.
    """
    named = [re.escape(n.id) for n in tree.nodes]
    named += [rf"{re.escape(d)}(?:-E\d+)?" for d in sorted(tree.linked_designs())]
    ids = re.compile(rf"(?<![0-9A-Za-z])(?:{'|'.join(named)})(?![0-9])")
    current = tree.current_round()

    def counted(text: str) -> list[Number]:
        text = unicodedata.normalize("NFKC", text)
        id_spans = [m.span() for m in ids.finditer(text)]
        round_spans = {m.span("n") for m in REFLECTION_NAMED.finditer(text)}
        numbers = []
        for match in _NUMBER.finditer(text):
            start, end = digits = match.span("digits")
            number = _number_of(match)
            if any(s <= start and end <= e for s, e in id_spans):
                continue
            if (
                digits in round_spans
                and not number.sign
                and 1 <= number.value <= current
            ):
                continue
            numbers.append(number)
        return numbers

    return counted


def _sign_of(written: str | None) -> Sign:
    if written is None:
        return ""
    return "+" if written == "+" else "-"


ViolationKind = Literal[
    "missing-event", "unlinked-design", "number-not-cited", "stated-without-verdict"
]
# Apart from ViolationKind: those are what is wrong with a text, which the page
# and the skills name one by one. A mark is not a text a writer can rewrite.
MarkViolationKind = Literal["unknown-judgment"]


@dataclass(frozen=True)
class CitedEvent:
    """A journal event an answer or a decision cites, as the check and the page read it."""

    id: str
    type: str
    direction: str | None
    content: str
    # The judgment the event was written for when delegated (journal.delegated_of).
    delegated: str | None = None


@dataclass(frozen=True)
class Violation:
    node_id: str
    round: int
    statement: int  # 1-based position in the answer
    kind: ViolationKind
    text: str


def find_violations(
    tree: QuestionTree,
    events: Mapping[str, str],
    *,
    without_verdict: frozenset[str] = frozenset(),
) -> list[Violation]:
    """Violations of the last answer of every node.

    *events* maps the id of each journal event that exists to its content text.
    *without_verdict* holds the designs a stated claim may not cite
    (``designs_without_verdict``). Earlier rounds are history that cannot be
    rewritten, so they are not checked.
    """
    designs = tree.designs_by_branch()
    counted = _counted_in(tree)
    violations: list[Violation] = []
    for node in tree.nodes:
        answer = node.current_answer()
        if answer is None:
            continue
        for position, statement in enumerate(answer.statements, start=1):
            found = _cite_problems(
                counted(statement.text), statement.cites, events, designs[node.id]
            )
            found += _verdict_problems(statement, without_verdict)
            violations += [
                Violation(node.id, answer.round, position, kind, text)
                for kind, text in found
            ]
    return violations


def _stated_designs(statement: AnswerStatement) -> list[str]:
    """The designs *statement* cites if it is stated, each once, in cite order."""
    if statement.strength is not Strength.stated:
        return []
    return list(dict.fromkeys(design_id_of(cite) for cite in statement.cites))


def _verdict_problems(
    statement: AnswerStatement, without_verdict: frozenset[str]
) -> list[tuple[ViolationKind, str]]:
    return [
        ("stated-without-verdict", design_id)
        for design_id in _stated_designs(statement)
        if design_id in without_verdict
    ]


_VERDICTS = frozenset({DesignStatus.supported, DesignStatus.rejected})


def designs_without_verdict(
    design_ids: Iterable[str], base_dir: Path
) -> frozenset[str]:
    """Those of *design_ids* that judge a hypothesis and are not supported or rejected.

    A claim that cites one of them is suggested at most (ADR-0079 7). The one
    rule: the check refuses with it, and a screen reads it to say which
    strength cannot be chosen. A design that does not exist is left out: its
    cites are missing events already.
    """
    found = set()
    for design_id in sorted(set(design_ids)):
        saved = load_design(design_id, base_dir)
        if not saved:
            continue
        design = AnalysisDesign.model_validate(saved)
        if design.form().judges and design.status not in _VERDICTS:
            found.add(design_id)
    return frozenset(found)


def stated_without_verdict(tree: QuestionTree, base_dir: Path) -> frozenset[str]:
    """The designs without a verdict that a stated claim of a current answer cites.

    A tree without a stated claim reads no design, so a tree saved before the
    mark existed is checked as it was.
    """
    cited = (
        design_id
        for node in tree.nodes
        if (answer := node.current_answer()) is not None
        for statement in answer.statements
        for design_id in _stated_designs(statement)
    )
    return designs_without_verdict(cited, base_dir)


@dataclass(frozen=True)
class DecisionViolation:
    position: int  # 1-based position in the decisions of the tree
    round: int
    kind: ViolationKind
    text: str


# What a writer refused for a number does next (ADR-0065). The exempt names are
# spelled out so that a writer does not take an id or a round out for nothing.
NUMBER_FIX = (
    "The number is in none of the cited events. If another event records it, "
    "cite the event that records it as well; if no event records it, take the "
    "number out of the text. An id of a node, of a linked design or of its "
    f"event, and the N of '{REFLECTION_OF_N}' up to the current round, are not "
    "counted as numbers. An id is one only in full, with its theme: the "
    "digits of a short id are counted."
)


# The check knows only whether a verdict is there, not what it was (ADR-0079).
VERDICT_FIX = (
    "The statement is stated, and the analysis named here tests a hypothesis "
    "that is neither supported nor rejected. Write the statement with strength "
    "suggested, or as an undetermined statement without a strength."
)

# The mark and the delegation record are written by commands only, so a writer
# has nothing to rewrite: the way out is the analyst's (ADR-0086 5, 6).
MARK_FIX = (
    "The record named here holds the mark of a delegated judgment, and the "
    "delegation record holds no such judgment for it. No rewrite repairs it: "
    "do not edit the mark or the delegation record. Tell the analyst which "
    "record it is, and that who decided it cannot be traced."
)

_FIXES: dict[ViolationKind | MarkViolationKind, str] = {
    "number-not-cited": NUMBER_FIX,
    "stated-without-verdict": VERDICT_FIX,
    "unknown-judgment": MARK_FIX,
}


@dataclass(frozen=True)
class ReasonViolation:
    kind: ViolationKind
    text: str


@dataclass(frozen=True)
class MarkViolation:
    """A mark of a delegated judgment that the delegation record does not back."""

    where: str  # the record that holds the mark: an event id, a decision, a statement
    kind: MarkViolationKind
    text: str  # the judgment id the mark names


def reported(
    violation: Violation | DecisionViolation | ReasonViolation | MarkViolation,
    tree: QuestionTree,
) -> dict:
    """A violation as a caller reads it: one with a way out carries its ``fix``.

    Every command that prints violations goes through here, so the same
    violation never says how to fix it in one place and not in another. The
    tree is required so that no caller can print a fix without the theme (#398).
    """
    shown = asdict(violation)
    if violation.kind in _FIXES:
        shown["fix"] = _FIXES[violation.kind] + _full_id_fix(violation, tree)
    return shown


def _full_id_fix(
    violation: Violation | DecisionViolation | ReasonViolation | MarkViolation,
    tree: QuestionTree,
) -> str:
    """The full id to write when the refused digits may be a short design id.

    Offered only for a design linked to the tree: the full id of any other
    design is counted as well, so writing it would be refused again (#398).
    """
    if violation.kind != "number-not-cited":
        return ""
    design_id = f"{tree.theme_id}-H{violation.text}"
    if design_id not in tree.linked_designs():
        return ""
    return (
        f" If {violation.text} is the number of the design H{violation.text}, "
        f"write its full id, {design_id}: the full id of a linked design is not "
        "counted."
    )


def _decision_violations(
    tree: QuestionTree, position: int, events: Mapping[str, str]
) -> list[DecisionViolation]:
    """A decision may cite an event of any design linked somewhere in the tree:
    the result of one node is the reason to go to another (ADR-0058).
    """
    decision = tree.decisions[position - 1]
    if not decision.cites:
        return []
    linked = tree.linked_designs()
    return [
        DecisionViolation(position, decision.round, kind, text)
        for kind, text in _cite_problems(
            _counted_in(tree)(decision.reason), decision.cites, events, linked
        )
    ]


def _cite_problems(
    numbers: Sequence[Number],
    cites: Sequence[str],
    events: Mapping[str, str],
    linked: set[str],
) -> list[tuple[ViolationKind, str]]:
    """What is wrong with a text whose *numbers* rest on *cites*, cites first.

    *numbers* are those the text claims, its names left out (``_counted_in``).
    """
    problems: list[tuple[ViolationKind, str]] = []
    for cite in cites:
        if cite not in events:
            problems.append(("missing-event", cite))
        if design_id_of(cite) not in linked:
            problems.append(("unlinked-design", cite))
    seen = {
        number
        for cite in cites
        if cite in events
        for number in numbers_in(events[cite])
    }
    for number in numbers:
        if number not in seen:
            seen.add(number)
            problems.append(("number-not-cited", number.token))
    return problems


def check_theme(theme_id: str, base_dir: Path = DEFAULT_BASE_DIR) -> list[Violation]:
    """Load the tree of *theme_id* and the journals its answers cite, then check.

    Raises ValueError for an invalid theme id, a missing tree, a tree that
    fails its schema or names another theme, or a cited event id that two
    events share, and OSError or YAMLError for a file that cannot be read.
    """
    from skills._shared.tree_read import load_tree_model  # tree_read imports this

    return check_tree(load_tree_model(theme_id, base_dir), base_dir)


def check_tree(tree: QuestionTree, base_dir: Path) -> list[Violation]:
    """Check a tree already in memory against the journals under *base_dir*."""
    from skills._shared.tree_read import cited_events  # tree_read imports this

    return check_cited(tree, *cited_events(current_cites(tree), base_dir), base_dir)


def check_cited(
    tree: QuestionTree,
    events: Mapping[str, CitedEvent],
    duplicated: Iterable[str],
    base_dir: Path,
) -> list[Violation]:
    """Check *tree* against cited events already read (``tree_read.cited_events``).

    *events* may hold more than the current answers cite. A cited id that two
    events share raises ValueError: which of them backs the answer is unknown.
    The designs a stated claim cites are read from *base_dir*.
    """
    _refuse_shared_ids(current_cites(tree), duplicated)
    return find_violations(
        tree,
        {i: e.content for i, e in events.items()},
        without_verdict=stated_without_verdict(tree, base_dir),
    )


def _refuse_shared_ids(cited: set[str], duplicated: Iterable[str]) -> None:
    for event_id in duplicated:
        if event_id in cited:
            raise ValueError(
                f"journal event '{event_id}' appears twice in the journal "
                f"of {design_id_of(event_id)}"
            )


def current_cites(tree: QuestionTree) -> set[str]:
    """The event ids the current answer of any node cites."""
    return {
        cite
        for node in tree.nodes
        if (answer := node.current_answer()) is not None
        for statement in answer.statements
        for cite in statement.cites
    }


def check_last_decision(tree: QuestionTree, base_dir: Path) -> list[DecisionViolation]:
    """Check the decision last appended to *tree* against the journals under *base_dir*.

    Only its own cites are read: an earlier decision is history, and what its
    journal holds now must not stop a new one. Raises ValueError for a cited
    event id that two events share.
    """
    from skills._shared.tree_read import cited_events  # tree_read imports this

    cited = set(tree.decisions[-1].cites)
    if not cited:
        return []
    events, duplicated = cited_events(cited, base_dir)
    _refuse_shared_ids(cited, duplicated)
    contents = {i: e.content for i, e in events.items()}
    return _decision_violations(tree, len(tree.decisions), contents)


def check_reason(
    tree: QuestionTree, reason: JudgmentReason, base_dir: Path
) -> list[ReasonViolation]:
    """Check the reason of a judgment against the journals under *base_dir*.

    The rule is the one of a decision that cites (ADR-0058): every cite exists
    and belongs to a design linked somewhere in the tree, and every number of
    the problem, the options and the criterion is in a cited event. Unlike a
    decision, a reason is checked even when it cites nothing: the numbers it
    states are those on record (Epic 39 US-4), so a number without a cite is
    not cited. Raises ValueError for a cited event id that two events share.
    """
    from skills._shared.tree_read import cited_events  # tree_read imports this

    cited = set(reason.cites)
    events, duplicated = cited_events(cited, base_dir)
    _refuse_shared_ids(cited, duplicated)
    counted = _counted_in(tree)
    numbers = [number for text in reason.texts() for number in counted(text)]
    return [
        ReasonViolation(kind, text)
        for kind, text in _cite_problems(
            numbers,
            reason.cites,
            {i: e.content for i, e in events.items()},
            tree.linked_designs(),
        )
    ]


def check_marks(tree: QuestionTree, base_dir: Path) -> list[MarkViolation]:
    """Reconcile every mark of a delegated judgment with the delegation record (ADR-0086 6).

    Read are the statements of every round, the decisions, and the journals of
    the designs linked in *tree*. A mark passes when the record of the theme
    holds the judgment it names, of the gate its kind of record takes
    (``strength`` for a statement, ``next_question`` for a decision,
    ``endings`` for a journal event), and, for a decision and a journal event,
    with the question or the design among its targets. A statement names no
    target: one that stays is carried into later rounds with its mark.
    Raises ValueError for a delegation record that does not read.
    """
    record = load_delegation(tree.theme_id, base_dir)

    def backed(judgment_id: object, gate: DelegatedGate, target: str | None) -> bool:
        if record is None or not isinstance(judgment_id, str):
            return False
        judgment = record.judgment(judgment_id)
        return (
            judgment is not None
            and judgment.gate is gate
            and (target is None or target in judgment.targets)
        )

    marks: list[tuple[str, object, DelegatedGate, str | None]] = [
        (
            f"{node.id} round {answer.round} statement {position}",
            statement.delegated,
            DelegatedGate.strength,
            None,
        )
        for node in tree.nodes
        for answer in node.answers
        for position, statement in enumerate(answer.statements, start=1)
        if statement.delegated is not None
    ]
    marks += [
        (
            f"decision {position}",
            decision.delegated,
            DelegatedGate.next_question,
            decision.node_id,
        )
        for position, decision in enumerate(tree.decisions, start=1)
        if decision.delegated is not None
    ]
    marks += [
        # The key, not ``delegated_of``: a mark that names nothing is a mark
        # without a judgment, not an event without a mark.
        (
            str(event.get("id")),
            event["metadata"]["delegated"],
            DelegatedGate.endings,
            design_id,
        )
        for design_id in sorted(tree.linked_designs())
        for event in journal_events(design_id, base_dir)
        if "delegated" in marks_held(event)
    ]
    return [
        MarkViolation(where, "unknown-judgment", str(judgment_id))
        for where, judgment_id, gate, target in marks
        if not backed(judgment_id, gate, target)
    ]


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tree_check")
    parser.add_argument("--theme", required=True)
    parser.add_argument("--base-dir", default=str(DEFAULT_BASE_DIR))
    args = parser.parse_args(argv)

    # Exit 2, not 1: for this command 1 means "violations found".
    try:
        # tree_read imports this module
        from skills._shared.tree_read import load_tree_model, tree_path

        base = resolve_base_dir(Path(args.base_dir))
        tree = load_tree_model(args.theme, base)
        violations = [*check_tree(tree, base), *check_marks(tree, base)]
        path = tree_path(args.theme, base)
    except Exception as exc:
        # Python would end an uncaught error with exit 1, which a caller reads
        # as "violations found" and tries to fix by rewriting the answer.
        print(f"tree_check: {exc}", file=sys.stderr)
        return 2

    json.dump(
        {"tree": str(path), "violations": [reported(v, tree) for v in violations]},
        sys.stdout,
        ensure_ascii=False,
    )
    return 1 if violations else 0


if __name__ == "__main__":
    raise SystemExit(_main())
