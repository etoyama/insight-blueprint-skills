"""Layer B, the part that reads the code of the notebook (Epic 41, Story 41.4).

The code is parsed with ``ast`` and never run. A call is known by the name its
module gives it through the imports of the notebook (``np.random.normal`` is
``numpy.random.normal``); a method of a value (``df.merge``) has no such name
and is known by its own.

The joins and the seeds are read in the whole file: a merge in ``data_load``
makes ``raw_df`` as much as one in ``data_prep``. The try statements and the
row drops are read from ``data_prep`` to ``verdict`` (Architecture, layer B);
``data_load`` and ``imports`` may handle a missing package or read a source.
Story 41.5 reads the steps of the lineage in ``invariants``, not here.
"""

from __future__ import annotations

import ast
from collections.abc import Iterator, Mapping

from insight_blueprint.models.run import (
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
)
from skills._shared.notebook_files import notebook_cells

# Each kind, with the count that breaks it when it is not 0.
_BREAKING = {
    "join_cardinality": "unvalidated",
    "expanding_steps": "without_expansion",
    "no_try": "try_blocks",
    "tracked_row_drops": "untracked_drops",
    "seeded_random": "unseeded",
}
KINDS = tuple(_BREAKING)
# The cells from data_prep to verdict.
_CELLS_READ = ("data_prep", "analysis", "viz", "verdict")
# A merge that tells pandas at most one row of the right matches each row.
_ONE_SIDE = frozenset({"1:1", "one_to_one", "m:1", "many_to_one"})
_MANY_SIDES = frozenset({"m:m", "many_to_many"})
# The counted join of Story 41.3: ``session.merge(left, right, on=..., expect=...)``.
_COUNTED_ONE_SIDE = frozenset({"1:1", "m:1"})
_COUNTED_MANY_SIDES = frozenset({"m:m"})
_DROPS = frozenset(
    {"drop_duplicates", "dropna", "head", "tail", "nlargest", "nsmallest", "query"}
)
# A drop only shown never becomes a table.
_SHOWN_BY = frozenset({"print", "display"})
_STDLIB_DRAWS = frozenset(
    {
        "random",
        "randint",
        "randrange",
        "choice",
        "choices",
        "shuffle",
        "sample",
        "uniform",
        "gauss",
        "normalvariate",
        "lognormvariate",
        "expovariate",
        "betavariate",
        "gammavariate",
        "triangular",
        "getrandbits",
    }
)
# Functions that draw through a keyword of their own.
_SEED_KEYWORDS = {
    "sklearn.model_selection.train_test_split": ("random_state",),
    "scipy.stats.bootstrap": ("random_state", "rng"),
    "scipy.stats.permutation_test": ("random_state", "rng"),
    "scipy.stats.monte_carlo_test": ("random_state", "rng"),
}

Observed = dict[str, int]


def code_results(notebook: str) -> list[InvariantResult]:
    """Layer B as the code tells it: one result per kind, in ``KINDS``.

    The labels are empty: the code names no metric or group of the design.
    """
    try:
        tree = ast.parse(notebook)
    # A deeply nested expression ends the parse with RecursionError, or with
    # MemoryError (CPython 3.14), as notebook_files.notebook_cells says.
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return [_result(kind, None) for kind in KINDS]
    names = _imported_names(tree)
    cells = _cells_read(notebook)
    expanding = _expanding_steps(tree, names)
    observed = {
        "join_cardinality": _joins(tree, names, expanding),
        "expanding_steps": _expansions(expanding, names),
        "no_try": None if cells is None else _tries(cells),
        "tracked_row_drops": None if cells is None else _drops(cells, names),
        "seeded_random": _draws(tree, names),
    }
    return [_result(kind, observed[kind]) for kind in KINDS]


def _result(kind: str, observed: Observed | None) -> InvariantResult:
    if observed is None:
        outcome = InvariantOutcome.not_checkable
    else:
        failed = observed[_BREAKING[kind]]
        outcome = InvariantOutcome.broken if failed else InvariantOutcome.held
    return InvariantResult(
        layer=InvariantLayer.B, kind=kind, outcome=outcome, observed=observed or {}
    )


def _cells_read(notebook: str) -> list[ast.Module] | None:
    """The cells from data_prep to verdict; None for cells the contract does not lay."""
    cells = notebook_cells(notebook)
    if cells is None:
        return None
    return [ast.parse(cell.source) for cell in cells if cell.name in _CELLS_READ]


# --- names ---------------------------------------------------------------------


def _imported_names(tree: ast.Module) -> dict[str, str]:
    """Each name the imports bind, with the dotted name of what it binds."""
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    names[alias.asname] = alias.name
                else:
                    top = alias.name.split(".")[0]
                    names[top] = top
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                names[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return names


def _dotted(node: ast.expr, names: Mapping[str, str]) -> str | None:
    """The module name of *node*; None for a name no import binds."""
    if isinstance(node, ast.Name):
        return names.get(node.id)
    if isinstance(node, ast.Attribute):
        base = _dotted(node.value, names)
        return None if base is None else f"{base}.{node.attr}"
    return None


def _method(call: ast.Call, names: Mapping[str, str]) -> str | None:
    """The name of the method *call* calls on a value, not on a module."""
    func = call.func
    if isinstance(func, ast.Attribute) and _dotted(func, names) is None:
        return func.attr
    return None


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def _is_none(node: ast.expr | None) -> bool:
    return node is None or (isinstance(node, ast.Constant) and node.value is None)


# --- join_cardinality ----------------------------------------------------------


def _sessions(tree: ast.Module, names: Mapping[str, str]) -> set[str]:
    """The names the notebook binds to a ``LineageSession(...)``."""
    return {
        target.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and (_dotted(node.value.func, names) or "").split(".")[-1] == "LineageSession"
        for target in node.targets
        if isinstance(target, ast.Name)
    }


def _join_sides(
    call: ast.Call, names: Mapping[str, str], sessions: set[str]
) -> tuple[ast.expr | None, frozenset[str], frozenset[str]] | None:
    """The side a join says, and the words of one side and of many; None for no join."""
    func = call.func
    if (
        isinstance(func, ast.Attribute)
        and func.attr == "merge"
        and isinstance(func.value, ast.Name)
        and func.value.id in sessions
    ):
        return _keyword(call, "expect"), _COUNTED_ONE_SIDE, _COUNTED_MANY_SIDES
    if _method(call, names) == "merge" or _dotted(func, names) == "pandas.merge":
        return _keyword(call, "validate"), _ONE_SIDE, _MANY_SIDES
    return None


def _joins(
    tree: ast.Module, names: Mapping[str, str], expanding: list[ast.AST | None]
) -> Observed:
    sessions = _sessions(tree, names)
    # A join of many to many adds rows: only a step that says so may hold one.
    in_expanding = {id(n) for step in expanding if step for n in ast.walk(step)}
    joins = unvalidated = 0
    for call in _calls(tree):
        sides = _join_sides(call, names, sessions)
        if sides is None:
            continue
        side, one, many = sides
        joins += 1
        # A side the code computes cannot be read without running it.
        said = side.value if isinstance(side, ast.Constant) else None
        if not (said in one or (said in many and id(call) in in_expanding)):
            unvalidated += 1
    return {"joins": joins, "unvalidated": unvalidated}


# --- expanding_steps -----------------------------------------------------------


def _expanding_steps(
    tree: ast.Module, names: Mapping[str, str]
) -> list[ast.AST | None]:
    """The function of each step that says it adds rows (``expands=True``).

    None for a step whose function the notebook does not define.
    """
    defined = {
        node.name: node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
    }
    steps: list[ast.AST | None] = []
    for call in _calls(tree):
        expands = _keyword(call, "expands")
        if not (
            _is_tracked_pipe(call, names)
            and isinstance(expands, ast.Constant)
            and expands.value is True
            and call.args
        ):
            continue
        function = call.args[0]
        if isinstance(function, ast.Lambda):
            steps.append(function)
        else:
            steps.append(
                defined.get(function.id) if isinstance(function, ast.Name) else None
            )
    return steps


def _adds_rows(call: ast.Call, names: Mapping[str, str]) -> bool:
    method = _method(call, names)
    return method in ("merge", "explode") or _dotted(call.func, names) in (
        "pandas.merge",
        "pandas.concat",
    )


def _expansions(expanding: list[ast.AST | None], names: Mapping[str, str]) -> Observed:
    # The other half, rows that grow in a step that does not say so, is in the
    # steps of the lineage (Story 41.5).
    without = sum(
        step is None or not any(_adds_rows(call, names) for call in _calls(step))
        for step in expanding
    )
    return {"expanding_steps": len(expanding), "without_expansion": without}


def _calls(node: ast.AST) -> Iterator[ast.Call]:
    return (n for n in ast.walk(node) if isinstance(n, ast.Call))


# --- no_try --------------------------------------------------------------------


def _tries(cells: list[ast.Module]) -> Observed:
    tries = sum(
        isinstance(node, ast.Try | ast.TryStar)
        for cell in cells
        for node in ast.walk(cell)
    )
    return {"try_blocks": tries}


# --- tracked_row_drops ---------------------------------------------------------


def _is_tracked_pipe(call: ast.Call, names: Mapping[str, str]) -> bool:
    name = _dotted(call.func, names)
    return name is not None and name.split(".")[-1] == "tracked_pipe"


def _drops(cells: list[ast.Module], names: Mapping[str, str]) -> Observed:
    tracked = {
        call.args[0].id
        for cell in cells
        for call in _calls(cell)
        if _is_tracked_pipe(call, names)
        and call.args
        and isinstance(call.args[0], ast.Name)
    }
    drops = sum(
        _method(call, names) in _DROPS
        for cell in cells
        for call in _untracked_calls(cell, tracked, names)
    )
    return {"untracked_drops": drops}


def _untracked_calls(
    node: ast.AST, tracked: set[str], names: Mapping[str, str]
) -> Iterator[ast.Call]:
    """The calls under *node*, but those a step of tracked_pipe makes or shows."""
    if (
        isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.name in tracked
    ):
        return
    if isinstance(node, ast.Call):
        if _is_tracked_pipe(node, names):
            return
        if isinstance(node.func, ast.Name) and node.func.id in _SHOWN_BY:
            return
        yield node
    for child in ast.iter_child_nodes(node):
        yield from _untracked_calls(child, tracked, names)


# --- seeded_random -------------------------------------------------------------


def _draws(tree: ast.Module, names: Mapping[str, str]) -> Observed:
    called = [(call, _dotted(call.func, names)) for call in _calls(tree)]
    numpy_seeded = any(name == "numpy.random.seed" for _, name in called)
    stdlib_seeded = any(name == "random.seed" for _, name in called)
    draws = unseeded = 0
    for call, name in called:
        seeded = _seeded(call, name, names, numpy_seeded, stdlib_seeded)
        if seeded is not None:
            draws += 1
            unseeded += not seeded
    return {"random_calls": draws, "unseeded": unseeded}


def _seeded(
    call: ast.Call,
    name: str | None,
    names: Mapping[str, str],
    numpy_seeded: bool,
    stdlib_seeded: bool,
) -> bool | None:
    """Whether *call* draws with a seed; None for a call that draws nothing.

    A draw from a generator the code made (``rng.normal``) is no call here:
    the call that made the generator is, and passes the seed or not.
    """
    if name is None:
        if _method(call, names) == "sample":  # DataFrame.sample
            return not _is_none(_keyword(call, "random_state"))
        return None
    module, _, function = name.rpartition(".")
    if name in _SEED_KEYWORDS:
        return any(not _is_none(_keyword(call, k)) for k in _SEED_KEYWORDS[name])
    if module == "numpy.random" and function != "seed":
        if function == "default_rng" or function[:1].isupper():
            # A generator, a bit generator, a RandomState: seeded by their argument.
            first = call.args[0] if call.args else _keyword(call, "seed")
            return not _is_none(first)
        return numpy_seeded
    if name == "random.Random":
        return bool(call.args) and not _is_none(call.args[0])
    if module == "random" and function in _STDLIB_DRAWS:
        return stdlib_seeded
    return None
