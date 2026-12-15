"""Which kinds of difference a notebook has from the base notebook (Epic 41, Story 41.7).

The run command tells an agent what it may fix without asking the analyst:
F1 (a join says one side), F2 (a seed for a draw), F3 (a field of ``results``
or of the verdict). Neither notebook is run. Each is read with ``ast`` into a
skeleton, the tree with the places an agent may fix taken out, and the values
of those places. A skeleton that differs is outside the kinds; values that
differ are judged by one small rule per kind.

The joins and the seeds are the calls ``invariants_code`` reads for layer B
(FLOW-0027), so a fix the layer B reader would not see is no fix here.
"""

from __future__ import annotations

import ast
import io
import math
import re
import tokenize
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from insight_blueprint.models.run import DiffKind
from skills._shared.invariants_code import (
    COUNTED_ONE_SIDE,
    ONE_SIDE,
    SEED_STATEMENTS,
    SeedPlace,
    dotted,
    imported_names,
    is_none,
    join_sides,
    lineage_sessions,
    seed_at,
    seed_family,
    seed_places,
    seeded_families,
)
from skills._shared.notebook_files import CONTRACT_CELLS, DATA_LOAD_CELL, notebook_cells

# The tokenizer's line ends, which ast line numbers count (as in notebook_files).
_LINE_BREAK = re.compile(r"\r\n|\r|\n")
_SEPARATOR = "# %%"
# A name no source can spell, so a slot is never a thing the notebook wrote.
_SLOT = "\0slot"
_JOIN = "\0join"
_FIELD_CELLS = frozenset({"analysis", "verdict"})
# Fields that hold a name or a path to one: an agent may point them elsewhere.
_POINTER_KEYS = frozenset({"lower", "upper", "p_value"})
_LEVEL = "level"
_FIELD_KEYS = _POINTER_KEYS | {_LEVEL}
# The cells that read ``results`` by the contract: the verdict is made of it,
# and the closing call takes it. No computation comes after them.
_READER_CELLS = frozenset({"verdict", "lineage"})
# The objects the contract names: results of the analysis and the verdict.
_CONTRACT_NAMES = frozenset({"results", "verdict"})
# What pandas calls the arguments after the right table, in order.
_PANDAS_POSITIONAL = ("how", "on")

Verdict = Literal["same", "legal", "illegal"]
# (form, the session of a counted join, the word a validate or expect says);
# the word is the text of a constant, "\0" and the dump of any other
# expression, or None for none.
_Join = tuple[str, str | None, str | None]


@dataclass(frozen=True)
class _Reading:
    """A notebook as the skeleton and the values of the places an agent may fix."""

    skeleton: str
    # The cell of each top-level statement left in the skeleton.
    cells: tuple[str, ...]
    joins: tuple[_Join, ...]
    # The seed of each draw: a whole number, None for none, or "\0" and a dump.
    seeds: tuple[int | str | None, ...]
    # (family, dump) of each module-level seed statement, as
    # ``numpy.random.seed(<whole number>)`` or ``random.seed(<whole number>)``.
    seed_calls: tuple[tuple[str, str], ...]
    # The families some call seeds anywhere in the notebook, nested or not.
    seed_families: frozenset[str]
    # The families a module-level seed statement comes too late for: a
    # statement above it already holds a draw that leans on that seed.
    late_seeds: frozenset[str]
    # (key, a number for a level, "\0" and a dump for the others).
    fields: tuple[tuple[str, int | float | str], ...]
    # The names of fields the source spells as a constant anywhere but as the
    # key of a dict or of an item written to ``results`` or ``verdict``: an
    # index, a ``get``, a column. A value put in such a field may be read.
    keys_named_elsewhere: frozenset[str]
    # Whether a cell before the verdict cell reads ``results`` or ``verdict``.
    results_read_early: bool


def _opaque(node: ast.expr) -> str:
    return "\0" + ast.dump(node)


def _word(node: ast.expr | None) -> str | None:
    if node is None or is_none(node):
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return _opaque(node)


def _seed(node: ast.expr | None) -> int | str | None:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if node is None or is_none(node):
        return None
    return _opaque(node)


def _is_number(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and type(node.value) in (int, float)


def _is_plain(node: ast.expr) -> bool:
    """A name, an attribute chain or a constant index, alone or wrapped in float, int, round."""
    if isinstance(node, ast.Name):
        return True
    if isinstance(node, ast.Attribute):
        return _is_plain(node.value)
    if isinstance(node, ast.Subscript):
        return _is_plain(node.value) and isinstance(node.slice, ast.Constant)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        if node.keywords:
            return False
        args = node.args
        if node.func.id in ("float", "int"):
            return len(args) == 1 and _is_plain(args[0])
        if node.func.id == "round":
            return (
                bool(args)
                and _is_plain(args[0])
                and all(isinstance(a, ast.Constant) for a in args[1:])
                and len(args) <= 2
            )
    return False


def _field_key(target: ast.expr) -> str | None:
    """The key of ``x[...]["key"] = ...``."""
    if (
        isinstance(target, ast.Subscript)
        and isinstance(target.slice, ast.Constant)
        and isinstance(target.slice.value, str)
    ):
        return target.slice.value
    return None


def _base(target: ast.expr) -> ast.Name | None:
    """The name a target is part of: ``results`` for ``results["a"][0]``."""
    while isinstance(target, ast.Subscript | ast.Attribute):
        target = target.value
    return target if isinstance(target, ast.Name) else None


def _take(call: ast.Call, place: SeedPlace) -> ast.expr | None:
    """The seed *call* passes at *place*, taken out of the call."""
    value = seed_at(call, place)
    if value is not None:
        if place[0] == "arg":
            del call.args[0]
        else:
            call.keywords = [k for k in call.keywords if k.arg != place[1]]
    return value


class _Reader(ast.NodeTransformer):
    """Turns a tree into its skeleton, noting the values of the places it takes out."""

    def __init__(self, tree: ast.Module, separators: Sequence[int]) -> None:
        self.tree = tree
        self.separators = separators
        self.names = imported_names(tree)
        self.sessions = lineage_sessions(tree, self.names)
        self.cell = ""
        self.seed_families = seeded_families(
            dotted(call.func, self.names)
            for call in ast.walk(tree)
            if isinstance(call, ast.Call)
        )
        self.joins: list[_Join] = []
        self.seeds: list[int | str | None] = []
        self.seed_calls: list[tuple[str, str]] = []
        self.fields: list[tuple[str, int | float | str]] = []
        # The nodes that write to the contract names: a read is any other.
        self.written: set[int] = set()
        self.depth = 0
        self.keys_named_elsewhere: set[str] = set()
        self.results_read_early = False

    def reading(self) -> _Reading:
        body: list[ast.stmt] = []
        cells: list[str] = []
        drawn: set[str] = set()
        late: set[str] = set()
        for statement in self.tree.body:
            self.cell = self._cell_of(statement.lineno)
            family = self._lifted_family(statement)
            if family is not None:
                self.seed_calls.append((family, ast.dump(statement)))
                late |= {family} & drawn
                continue
            drawn |= self._families_drawn(statement)
            read = self.visit(statement)
            if read is not None:
                body.append(read)
                cells.append(self.cell)
        # Only now is every write known, so that what is left is a read.
        for statement, cell in zip(body, cells, strict=True):
            self._note_reads(statement, cell)
        self.tree.body = body
        return _Reading(
            skeleton=ast.dump(self.tree),
            cells=tuple(cells),
            joins=tuple(self.joins),
            seeds=tuple(self.seeds),
            seed_calls=tuple(self.seed_calls),
            seed_families=self.seed_families,
            late_seeds=frozenset(late),
            fields=tuple(self.fields),
            keys_named_elsewhere=frozenset(self.keys_named_elsewhere),
            results_read_early=self.results_read_early,
        )

    def _note_reads(self, statement: ast.AST, cell: str) -> None:
        """Note what *statement* of *cell*, the fields taken out, still says of the fields.

        A ``results`` read inside a function counts too: the narrow side.
        """
        for node in ast.walk(statement):
            if id(node) in self.written:
                continue
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and node.value in _FIELD_KEYS
            ):
                self.keys_named_elsewhere.add(node.value)
            elif isinstance(node, ast.Name) and node.id in _CONTRACT_NAMES:
                self.results_read_early |= cell not in _READER_CELLS

    def _cell_of(self, line: int) -> str:
        passed = sum(start <= line for start in self.separators)
        return CONTRACT_CELLS[passed - 1] if passed else ""

    def _open(self) -> bool:
        # data_load holds the connection values; nothing in it is an agent's to fix.
        return self.cell != DATA_LOAD_CELL

    def _lifted_family(self, statement: ast.stmt) -> str | None:
        """The family *statement* seeds when it is a seed statement to take out, else None.

        Only one at module level is taken out. One in a block stays: whether
        it runs is the block's, so it is no statement an agent may add.
        """
        if not (self._open() and isinstance(statement, ast.Expr)):
            return None
        value = statement.value
        if (
            isinstance(value, ast.Call)
            and len(value.args) == 1
            and not value.keywords
            and isinstance(value.args[0], ast.Constant)
            and type(value.args[0].value) is int
        ):
            return SEED_STATEMENTS.get(dotted(value.func, self.names) or "")
        return None

    def _families_drawn(self, statement: ast.stmt) -> set[str]:
        """The families of the draws in *statement*, run now or in a function it defines."""
        return {
            family
            for call in ast.walk(statement)
            if isinstance(call, ast.Call)
            and (family := seed_family(call, dotted(call.func, self.names), self.names))
        }

    def visit_Call(self, node: ast.Call) -> ast.AST:
        if self._open():
            join = join_sides(node, self.names, self.sessions)
            if join is not None:
                node = self._joined(node, join[0], self._is_counted(node))
            else:
                name = dotted(node.func, self.names)
                for place in seed_places(node, name, self.names) or ():
                    self.seeds.append(_seed(_take(node, place)))
        return self.generic_visit(node)

    def _is_counted(self, join: ast.Call) -> bool:
        """Whether *join* is the merge of a lineage session, which counts its rows."""
        func = join.func
        return (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id in self.sessions
        )

    def _joined(self, call: ast.Call, side: ast.expr | None, counted: bool) -> ast.Call:
        """*call* as ``\\0join(left, right, **keywords)``, or as it is when it cannot be named."""
        func = call.func
        args = list(call.args)
        if any(isinstance(a, ast.Starred) for a in args) or any(
            k.arg is None for k in call.keywords
        ):
            return call
        if counted or dotted(func, self.names) == "pandas.merge":
            named, need = (() if counted else _PANDAS_POSITIONAL), 2
            if len(args) < need:
                return call
            left, right, rest = args[0], args[1], args[2:]
        else:
            named, need = _PANDAS_POSITIONAL, 1
            if len(args) < need or not isinstance(func, ast.Attribute):
                return call
            left, right, rest = func.value, args[0], args[1:]
        own = "expect" if counted else "validate"
        keywords = {k.arg: k.value for k in call.keywords if k.arg != own}
        for name, value in zip(named, rest, strict=False):
            if name in keywords:
                return call
            keywords[name] = value
        rest = rest[len(named) :]
        keywords.setdefault("how", ast.Constant("inner"))
        session = (
            func.value.id
            if counted
            and isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            else None
        )
        self.joins.append(("counted" if counted else "plain", session, _word(side)))
        return ast.copy_location(
            ast.Call(
                func=ast.Name(id=_JOIN, ctx=ast.Load()),
                args=[left, right, *rest],
                keywords=[
                    ast.keyword(arg=key, value=value)
                    for key, value in sorted(keywords.items())
                ],
            ),
            call,
        )

    def _nested(self, node: ast.AST) -> ast.AST:
        # A ``results`` written inside a function is a local of it, not the contract's.
        self.depth += 1
        node = self.generic_visit(node)
        self.depth -= 1
        return node

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _nested

    def visit_Assign(self, node: ast.Assign) -> ast.AST:
        # One target only: with two, the key of one would stand for the other.
        if self.cell in _FIELD_CELLS and len(node.targets) == 1 and not self.depth:
            target = node.targets[0]
            base = _base(target)
            if base is not None and base.id in _CONTRACT_NAMES:
                self.written.add(id(base))
                if isinstance(target, ast.Subscript):
                    self.written.add(id(target.slice))
                node.value = self._field(_field_key(target), node.value)
                self._slot_literal(node.value)
        return self.generic_visit(node)

    def _slot_literal(self, node: ast.expr) -> None:
        """Slot the fields of the dicts written out in *node*, a dict or a list of them.

        A dict handed to a call is not followed: what the call makes of it
        is a computation.
        """
        if isinstance(node, ast.Dict):
            self.written.update(id(key) for key in node.keys)
            node.values = [
                self._field(key.value if isinstance(key, ast.Constant) else None, value)
                for key, value in zip(node.keys, node.values, strict=True)
            ]
            for value in node.values:
                self._slot_literal(value)
        elif isinstance(node, ast.List | ast.Tuple):
            for element in node.elts:
                self._slot_literal(element)

    def _field(self, key: object, value: ast.expr) -> ast.expr:
        """A slot in place of *value* when an agent may fix this field, else *value*."""
        if key == _LEVEL and _is_number(value):
            self.fields.append((_LEVEL, ast.literal_eval(value)))
        elif key in _POINTER_KEYS and _is_plain(value):
            self.fields.append((str(key), _opaque(value)))
        else:
            return value
        return ast.Name(id=_SLOT, ctx=ast.Load())


def _separator_lines(source: str) -> list[int]:
    return sorted(
        token.start[0]
        for token in tokenize.generate_tokens(io.StringIO(source).readline)
        if token.type == tokenize.COMMENT
        and token.start[1] == 0
        and token.string.startswith(_SEPARATOR)
    )


def _read(text: str) -> _Reading | None:
    """The reading of *text*; None for a notebook that is not the contract's or does not parse."""
    try:
        # The contract check also keeps the separators to the seven in order.
        if notebook_cells(text) is None:
            return None
        source = "\n".join(_LINE_BREAK.split(text))
        return _Reader(ast.parse(source), _separator_lines(source)).reading()
    except (SyntaxError, ValueError, tokenize.TokenError, RecursionError, MemoryError):
        return None


# --- what a value may change to -------------------------------------------------

Judge = Callable[[_Reading, _Reading], Verdict]


def _pairwise(
    values: Callable[[_Reading], Sequence[Any]], legal: Callable[[Any, Any], bool]
) -> Judge:
    def judge(old: _Reading, new: _Reading) -> Verdict:
        before, after = values(old), values(new)
        if before == after:
            return "same"
        if len(before) != len(after):
            return "illegal"
        changed = [(a, b) for a, b in zip(before, after, strict=True) if a != b]
        return "legal" if all(legal(a, b) for a, b in changed) else "illegal"

    return judge


def _join_fixed(old: _Join, new: _Join) -> bool:
    (old_form, old_session, _), (form, session, word) = old, new
    if old_form == "counted" and form == "plain":
        return False
    if old_form == "counted" and old_session != session:
        return False
    return word in (COUNTED_ONE_SIDE if form == "counted" else ONE_SIDE)


def _seed_given(old: int | str | None, new: int | str | None) -> bool:
    # A seed that was there is not changed: an agent could search for one that passes.
    return old is None and type(new) is int


def _field_fixed(old: tuple[str, Any], new: tuple[str, Any]) -> bool:
    key, was = old
    _, value = new
    if key != _LEVEL:
        return True
    # A level written as a percent is put as a fraction; no other change is a fix.
    return 1 < was < 100 and math.isclose(value, was / 100, rel_tol=1e-9)


def _fields_fixed(old: _Reading, new: _Reading) -> Verdict:
    """Fields may be put right when nothing in the notebook can read their value."""
    verdict = _pairwise(lambda r: r.fields, _field_fixed)(old, new)
    if verdict != "legal":
        return verdict
    changed = {a[0] for a, b in zip(old.fields, new.fields, strict=True) if a != b}
    read = new.results_read_early or changed & new.keys_named_elsewhere
    return "illegal" if read else "legal"


def _seed_calls_added(old: _Reading, new: _Reading) -> Verdict:
    """Seed statements may be added, one for a family the base never seeds."""
    if old.seed_calls == new.seed_calls:
        return "same"
    rest = iter(new.seed_calls)
    if not all(call in rest for call in old.seed_calls):
        return "illegal"
    left = list(new.seed_calls)
    for call in old.seed_calls:
        left.remove(call)
    families = [family for family, _ in left]
    # A seed below a draw of its family seeds nothing the draw used.
    fresh = len(set(families)) == len(families) and not set(families) & (
        old.seed_families | new.late_seeds
    )
    return "legal" if fresh else "illegal"


# Each kind with the rule for a change of the values it reads.
_UNITS: tuple[tuple[DiffKind, Judge], ...] = (
    (DiffKind.F1, _pairwise(lambda r: r.joins, _join_fixed)),
    (DiffKind.F2, _pairwise(lambda r: r.seeds, _seed_given)),
    (DiffKind.F2, _seed_calls_added),
    (DiffKind.F3, _fields_fixed),
)


def _sound_intervals_hold(observed: Mapping[str, float]) -> bool:
    """Whether every break of the intervals is a reversed pair of ends or a level.

    A reversed interval also counts its value as outside, so a value outside
    an interval that is the right way round shows as the count that is over.
    That one is a finding of the analysis, and pointing the ends elsewhere
    would only hide it.
    """
    reversed_ = observed.get("reversed", 0)
    return observed.get("value_outside", 0) <= reversed_ and bool(
        reversed_ or observed.get("level_out_of_range", 0)
    )


# The kind whose rule above reads the place a broken invariant points at, and
# what the counts of the break must show for a fix of that kind to be one.
_FIXES: dict[str, tuple[DiffKind, Callable[[Mapping[str, float]], bool]]] = {
    "join_cardinality": (DiffKind.F1, lambda observed: True),
    "seeded_random": (DiffKind.F2, lambda observed: True),
    "p_value_range": (DiffKind.F3, lambda observed: True),
    "interval_bounds": (DiffKind.F3, _sound_intervals_hold),
}


def fixable_by(kind: str, observed: Mapping[str, float]) -> DiffKind | None:
    """The kind of difference that fixes a broken invariant; None for the analyst's."""
    fix = _FIXES.get(kind)
    return fix[0] if fix is not None and fix[1](observed) else None


def classify_diff(before: str, after: str) -> list[DiffKind]:
    """The kinds of difference of the notebook *after* from the base *before*.

    Each of F1 to F3 in the order of ``DiffKind``, once, when the change of its
    places is one an agent may make; ``outside`` when anything else differs.
    Comments and blank lines are no difference.
    """
    if before == after:
        return []
    old, new = _read(before), _read(after)
    if old is None or new is None or old.cells != new.cells:
        return [DiffKind.outside]
    kinds: set[DiffKind] = set()
    outside = old.skeleton != new.skeleton
    for kind, judge in _UNITS:
        verdict = judge(old, new)
        if verdict == "legal":
            kinds.add(kind)
        outside = outside or verdict == "illegal"
    if outside:
        kinds.add(DiffKind.outside)
    return sorted(kinds, key=list(DiffKind).index)
