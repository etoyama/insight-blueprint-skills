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
import re
import tokenize
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from insight_blueprint.models.run import DiffKind
from skills._shared.invariants_code import (
    COUNTED_ONE_SIDE,
    ONE_SIDE,
    SEED_KEYWORDS,
    dotted,
    imported_names,
    join_sides,
    lineage_sessions,
    seeded,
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
_SEED_STATEMENTS = frozenset({"numpy.random.seed", "random.seed"})
# What pandas calls the arguments after the right table, in order.
_PANDAS_POSITIONAL = ("how", "on")

Verdict = Literal["same", "legal", "illegal"]
_Place = tuple[Literal["arg", "kw"], int | str]


@dataclass(frozen=True)
class _Reading:
    """A notebook as the skeleton and the values of the places an agent may fix."""

    skeleton: str
    # The cell of each top-level statement left in the skeleton.
    cells: tuple[str, ...]
    # (form, the word a validate or expect says); the word is the text of a
    # constant, "\0" and the dump of any other expression, or None for none.
    joins: tuple[tuple[str, str | None], ...]
    # The seed of each draw: a whole number, None for none, or "\0" and a dump.
    seeds: tuple[int | str | None, ...]
    # The dump of each ``numpy.random.seed(<whole number>)`` statement.
    seed_calls: tuple[str, ...]
    # (key, a number for a level, "\0" and a dump for the others).
    fields: tuple[tuple[str, int | float | str], ...]


def _opaque(node: ast.expr) -> str:
    return "\0" + ast.dump(node)


def _word(node: ast.expr | None) -> str | None:
    if node is None or (isinstance(node, ast.Constant) and node.value is None):
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return _opaque(node)


def _seed(node: ast.expr | None) -> int | str | None:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if node is None or (isinstance(node, ast.Constant) and node.value is None):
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


def _seed_places(call: ast.Call, name: str | None) -> list[_Place]:
    """Where a call that draws takes its seed; the branches of ``invariants_code.seeded``."""
    if name is None:  # DataFrame.sample
        return [("kw", "random_state")]
    if name in SEED_KEYWORDS:
        return [("kw", key) for key in SEED_KEYWORDS[name]]
    module, _, function = name.rpartition(".")
    if module == "numpy.random" and (
        function == "default_rng" or function[:1].isupper()
    ):
        return [("arg", 0)] if call.args else [("kw", "seed")]
    if name == "random.Random":
        return [("arg", 0)]
    return []


def _take(call: ast.Call, place: _Place) -> ast.expr | None:
    kind, where = place
    if kind == "arg":
        return call.args.pop(0) if call.args else None
    for index, keyword in enumerate(call.keywords):
        if keyword.arg == where:
            return call.keywords.pop(index).value
    return None


class _Reader(ast.NodeTransformer):
    """Turns a tree into its skeleton, noting the values of the places it takes out."""

    def __init__(self, tree: ast.Module, separators: Sequence[int]) -> None:
        self.tree = tree
        self.separators = separators
        self.names = imported_names(tree)
        self.sessions = lineage_sessions(tree, self.names)
        self.cell = ""
        self.joins: list[tuple[str, str | None]] = []
        self.seeds: list[int | str | None] = []
        self.seed_calls: list[str] = []
        self.fields: list[tuple[str, int | float | str]] = []

    def reading(self) -> _Reading:
        body: list[ast.stmt] = []
        cells: list[str] = []
        for statement in self.tree.body:
            self.cell = self._cell_of(statement.lineno)
            read = self.visit(statement)
            if read is not None:
                body.append(read)
                cells.append(self.cell)
        self.tree.body = body
        return _Reading(
            skeleton=ast.dump(self.tree),
            cells=tuple(cells),
            joins=tuple(self.joins),
            seeds=tuple(self.seeds),
            seed_calls=tuple(self.seed_calls),
            fields=tuple(self.fields),
        )

    def _cell_of(self, line: int) -> str:
        passed = sum(start <= line for start in self.separators)
        return CONTRACT_CELLS[passed - 1] if passed else ""

    def _open(self) -> bool:
        # data_load holds the connection values; nothing in it is an agent's to fix.
        return self.cell != DATA_LOAD_CELL

    def visit_Expr(self, node: ast.Expr) -> ast.AST | None:
        if self._open() and self._is_seed_statement(node.value):
            self.seed_calls.append(ast.dump(node))
            return None
        return self.generic_visit(node)

    def _is_seed_statement(self, value: ast.expr) -> bool:
        return (
            isinstance(value, ast.Call)
            and dotted(value.func, self.names) in _SEED_STATEMENTS
            and len(value.args) == 1
            and not value.keywords
            and isinstance(value.args[0], ast.Constant)
            and type(value.args[0].value) is int
        )

    def visit_Call(self, node: ast.Call) -> ast.AST:
        if self._open():
            join = join_sides(node, self.names, self.sessions)
            if join is not None:
                node = self._joined(node, join[0], join[1] is COUNTED_ONE_SIDE)
            else:
                name = dotted(node.func, self.names)
                if seeded(node, name, self.names, False, False) is not None:
                    for place in _seed_places(node, name):
                        self.seeds.append(_seed(_take(node, place)))
        return self.generic_visit(node)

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
        self.joins.append(("counted" if counted else "plain", _word(side)))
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

    def visit_Dict(self, node: ast.Dict) -> ast.AST:
        if self.cell in _FIELD_CELLS:
            node.values = [
                self._field(key.value if isinstance(key, ast.Constant) else None, value)
                for key, value in zip(node.keys, node.values, strict=True)
            ]
        return self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> ast.AST:
        if self.cell in _FIELD_CELLS:
            keys = [key for key in map(_field_key, node.targets) if key is not None]
            if keys:
                node.value = self._field(keys[0], node.value)
        return self.generic_visit(node)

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


def _pairwise(
    legal: Callable[[Any, Any], bool],
) -> Callable[[Sequence, Sequence], Verdict]:
    def judge(old: Sequence, new: Sequence) -> Verdict:
        if old == new:
            return "same"
        if len(old) != len(new):
            return "illegal"
        changed = [(a, b) for a, b in zip(old, new, strict=True) if a != b]
        return "legal" if all(legal(a, b) for a, b in changed) else "illegal"

    return judge


def _join_fixed(old: tuple[str, str | None], new: tuple[str, str | None]) -> bool:
    form, word = new
    return word in (COUNTED_ONE_SIDE if form == "counted" else ONE_SIDE)


def _seed_given(old: int | str | None, new: int | str | None) -> bool:
    # A seed that was there is not changed: an agent could search for one that passes.
    return old is None and type(new) is int


def _field_fixed(old: tuple[str, Any], new: tuple[str, Any]) -> bool:
    key, value = new
    return key != _LEVEL or (isinstance(value, int | float) and 0 < value < 1)


def _seed_calls_added(old: Sequence[str], new: Sequence[str]) -> Verdict:
    if old == new:
        return "same"
    rest = iter(new)
    return "legal" if all(call in rest for call in old) else "illegal"


# Each kind with the list of values it reads and the rule for a change of them.
_UNITS: tuple[tuple[DiffKind, str, Callable[[Sequence, Sequence], Verdict]], ...] = (
    (DiffKind.F1, "joins", _pairwise(_join_fixed)),
    (DiffKind.F2, "seeds", _pairwise(_seed_given)),
    (DiffKind.F2, "seed_calls", _seed_calls_added),
    (DiffKind.F3, "fields", _pairwise(_field_fixed)),
)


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
    for kind, name, judge in _UNITS:
        verdict = judge(getattr(old, name), getattr(new, name))
        if verdict == "legal":
            kinds.add(kind)
        outside = outside or verdict == "illegal"
    if outside:
        kinds.add(DiffKind.outside)
    return sorted(kinds, key=list(DiffKind).index)
