"""Layer B, the part that reads the code of the notebook (Epic 41, Story 41.4).

The code is parsed with ``ast`` and never run. A call is known by the name its
module gives it through the imports of the notebook (``np.random.normal`` is
``numpy.random.normal``); a method of a value (``df.merge``) has no such name
and is known by its own.

The joins and the seeds are read in the whole file: a merge in ``data_load``
makes ``raw_df`` as much as one in ``data_prep``. The try statements are read
from ``data_prep`` to ``verdict`` (Architecture, layer B); ``data_load`` and
``imports`` may handle a missing package or read a source. The row drops are
read in ``data_prep`` only.
Story 41.5 reads the steps of the lineage in ``invariants``, not here.
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Iterable, Iterator, Mapping, Set
from dataclasses import dataclass
from typing import Literal

from insight_blueprint.models.run import InvariantLayer, InvariantResult
from skills._shared.invariant_counts import Observed, counted
from skills._shared.notebook_files import notebook_cells

# The cells where no try may be, and the one where rows go only through tracked_pipe.
_CELLS_READ = ("data_prep", "analysis", "viz", "verdict")
_PREP_CELL = "data_prep"
# A merge that tells pandas at most one row of the right matches each row.
ONE_SIDE = frozenset({"1:1", "one_to_one", "m:1", "many_to_one"})
_MANY_SIDES = frozenset({"m:m", "many_to_many"})
# The counted join of Story 41.3: ``session.merge(left, right, on=..., expect=...)``.
COUNTED_ONE_SIDE = frozenset({"1:1", "m:1"})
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
# The calls that seed every later draw of a family, by the family.
SEED_STATEMENTS: Mapping[str, Literal["numpy", "random"]] = {
    "numpy.random.seed": "numpy",
    "random.seed": "random",
}
# Functions that draw through a keyword of their own.
_SEED_KEYWORDS = {
    "sklearn.model_selection.train_test_split": ("random_state",),
    "scipy.stats.bootstrap": ("random_state", "rng"),
    "scipy.stats.permutation_test": ("random_state", "rng"),
    "scipy.stats.monte_carlo_test": ("random_state", "rng"),
}


@dataclass(frozen=True)
class _Step:
    """One tracked_pipe step: the functions it runs, and whether it says it adds rows.

    The functions are the one it takes (a def, an assigned lambda, one inside
    ``functools.partial``, or a lambda in place) and the notebook's functions
    that one calls by name. None of them for a function the notebook does not define.
    """

    functions: tuple[ast.AST, ...]
    expands: bool


@dataclass(frozen=True)
class _Code:
    """The notebook as parsed once, with what every reader looks up in it."""

    tree: ast.Module
    names: Mapping[str, str]  # each imported name, with the dotted name it binds
    # The cells from data_prep to verdict by name; None off the contract.
    cells: Mapping[str, ast.Module] | None
    steps: list[_Step]
    # The names of the functions some step runs: the cells are parsed apart
    # from the whole file, so a cell knows a step only by name.
    step_names: frozenset[str]


def _read(notebook: str) -> _Code:
    tree = ast.parse(notebook)
    names = imported_names(tree)
    defined = _defined_functions(tree)
    steps = _steps(tree, names, defined)
    ran = {id(function) for step in steps for function in step.functions}
    step_names = frozenset(name for name, node in defined.items() if id(node) in ran)
    return _Code(tree, names, _cells_read(notebook), steps, step_names)


def code_results(notebook: str) -> list[InvariantResult]:
    """Layer B as the code tells it: one result per kind of ``_READERS``, in its order.

    The labels are empty: the code names no metric or group of the design.
    Code that does not parse, or that nests deeper than Python reads, gives
    not_checkable: no invariant stops the run (Architecture, 失敗の扱い).
    """
    try:
        code = _read(notebook)
        observed = [read(code) for _, _, read in _READERS]
    # A deeply nested expression ends the parse with RecursionError, or with
    # MemoryError (CPython 3.14), as notebook_files.notebook_cells says.
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        observed = [None] * len(_READERS)
    return [
        counted(InvariantLayer.B, kind, counts, breaking)
        for (kind, breaking, _), counts in zip(_READERS, observed, strict=True)
    ]


def _cells_read(notebook: str) -> dict[str, ast.Module] | None:
    """The cells from data_prep to verdict; None for cells the contract does not lay."""
    cells = notebook_cells(notebook)
    if cells is None:
        return None
    return {c.name: ast.parse(c.source) for c in cells if c.name in _CELLS_READ}


# --- names ---------------------------------------------------------------------


def imported_names(tree: ast.Module) -> dict[str, str]:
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


def dotted(node: ast.expr, names: Mapping[str, str]) -> str | None:
    """The module name of *node*; None for a name no import binds."""
    # A loop, not a recursion: a chain of a thousand attributes parses.
    attributes: list[str] = []
    while isinstance(node, ast.Attribute):
        attributes.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name) or node.id not in names:
        return None
    return ".".join([names[node.id], *reversed(attributes)])


def _method(call: ast.Call, names: Mapping[str, str]) -> str | None:
    """The name of the method *call* calls on a value, not on a module."""
    func = call.func
    if isinstance(func, ast.Attribute) and dotted(func, names) is None:
        return func.attr
    return None


def _keyword(call: ast.Call, name: str) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == name), None)


def is_none(node: ast.expr | None) -> bool:
    return node is None or (isinstance(node, ast.Constant) and node.value is None)


# --- join_cardinality ----------------------------------------------------------


def lineage_sessions(tree: ast.Module, names: Mapping[str, str]) -> set[str]:
    """The names the notebook binds to a ``LineageSession(...)``."""
    return {
        target.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and (dotted(node.value.func, names) or "").split(".")[-1] == "LineageSession"
        for target in node.targets
        if isinstance(target, ast.Name)
    }


def join_sides(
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
        return _keyword(call, "expect"), COUNTED_ONE_SIDE, _COUNTED_MANY_SIDES
    if _method(call, names) == "merge" or dotted(func, names) == "pandas.merge":
        return _keyword(call, "validate"), ONE_SIDE, _MANY_SIDES
    return None


def _joins(code: _Code) -> Observed:
    sessions = lineage_sessions(code.tree, code.names)
    # A join of many to many adds rows: only a step that says so may hold one.
    in_expanding = {
        id(node)
        for step in code.steps
        if step.expands
        for function in step.functions
        for node in ast.walk(function)
    }
    joins = unvalidated = 0
    for call in _calls(code.tree):
        sides = join_sides(call, code.names, sessions)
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


def _defined_functions(tree: ast.Module) -> dict[str, ast.AST]:
    """Each function the notebook defines by name: a def or an assigned lambda."""
    defined: dict[str, ast.AST] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            defined[node.name] = node
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Lambda):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    defined[target.id] = node.value
    return defined


def _step_function(
    call: ast.Call, names: Mapping[str, str], defined: Mapping[str, ast.AST]
) -> ast.AST | None:
    """The function a tracked_pipe *call* takes; None for one the code cannot name."""
    function = call.args[0]
    if (
        isinstance(function, ast.Call)
        and dotted(function.func, names) == "functools.partial"
        and function.args
    ):
        function = function.args[0]
    if isinstance(function, ast.Lambda):
        return function
    return defined.get(function.id) if isinstance(function, ast.Name) else None


def _with_helpers(
    function: ast.AST, defined: Mapping[str, ast.AST]
) -> tuple[ast.AST, ...]:
    """*function* and the notebook's functions it calls by name: they run in the step."""
    found = {id(function): function}
    unread = [function]
    while unread:
        for call in _calls(unread.pop()):
            helper = (
                defined.get(call.func.id) if isinstance(call.func, ast.Name) else None
            )
            if helper is not None and id(helper) not in found:
                found[id(helper)] = helper
                unread.append(helper)
    return tuple(found.values())


def _steps(
    tree: ast.Module, names: Mapping[str, str], defined: Mapping[str, ast.AST]
) -> list[_Step]:
    steps: list[_Step] = []
    for call in _calls(tree):
        if not (_is_tracked_pipe(call, names) and call.args):
            continue
        function = _step_function(call, names, defined)
        expands = _keyword(call, "expands")
        steps.append(
            _Step(
                functions=() if function is None else _with_helpers(function, defined),
                expands=isinstance(expands, ast.Constant) and expands.value is True,
            )
        )
    return steps


def _adds_rows(call: ast.Call, names: Mapping[str, str]) -> bool:
    method = _method(call, names)
    return method in ("merge", "explode") or dotted(call.func, names) in (
        "pandas.merge",
        "pandas.concat",
    )


def _expansions(code: _Code) -> Observed:
    # The other half, rows that grow in a step that does not say so, is in the
    # steps of the lineage (Story 41.5).
    expanding = [step for step in code.steps if step.expands]
    without = sum(
        not any(
            _adds_rows(call, code.names)
            for function in step.functions
            for call in _calls(function)
        )
        for step in expanding
    )
    return {"expanding_steps": len(expanding), "without_expansion": without}


def _calls(node: ast.AST) -> Iterator[ast.Call]:
    return (n for n in ast.walk(node) if isinstance(n, ast.Call))


# --- no_try --------------------------------------------------------------------


def _tries(code: _Code) -> Observed | None:
    if code.cells is None:
        return None
    tries = sum(
        isinstance(node, ast.Try | ast.TryStar)
        for cell in code.cells.values()
        for node in ast.walk(cell)
    )
    return {"try_blocks": tries}


# --- tracked_row_drops ---------------------------------------------------------


def _is_tracked_pipe(call: ast.Call, names: Mapping[str, str]) -> bool:
    name = dotted(call.func, names)
    return name is not None and name.split(".")[-1] == "tracked_pipe"


def _drops(code: _Code) -> Observed | None:
    if code.cells is None:
        return None
    tracked = code.step_names
    # Only data_prep: a subset in analysis or viz is how a metric or a figure
    # is made, and layer E holds the denominator to the named step.
    drops = sum(
        _method(call, code.names) in _DROPS
        for call in _untracked_calls(code.cells[_PREP_CELL], tracked, code.names)
    )
    return {"untracked_drops": drops}


def _defines_a_step(node: ast.AST, tracked: frozenset[str]) -> bool:
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
        return node.name in tracked
    return (
        isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Lambda)
        and any(isinstance(t, ast.Name) and t.id in tracked for t in node.targets)
    )


def _shows(node: ast.AST) -> bool:
    """Whether *node* is a call written alone, to show rows; never one in place."""
    if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)):
        return False
    inplace = _keyword(node.value, "inplace")
    return not (isinstance(inplace, ast.Constant) and inplace.value is True)


def _untracked_calls(
    cell: ast.Module, tracked: frozenset[str], names: Mapping[str, str]
) -> Iterator[ast.Call]:
    """The calls of *cell*, but those a step of tracked_pipe makes or that are shown."""
    stack: list[ast.AST] = [cell]
    while stack:
        node = stack.pop()
        if _defines_a_step(node, tracked) or _shows(node):
            continue
        if isinstance(node, ast.Call):
            if _is_tracked_pipe(node, names):
                continue
            if isinstance(node.func, ast.Name) and node.func.id in _SHOWN_BY:
                continue
            yield node
        stack.extend(ast.iter_child_nodes(node))


# --- seeded_random -------------------------------------------------------------


def _draws(code: _Code) -> Observed:
    names = code.names
    called = [(call, dotted(call.func, names)) for call in _calls(code.tree)]
    families = seeded_families(name for _, name in called)
    draws = unseeded = 0
    for call, name in called:
        is_seeded = _seeded(call, name, names, families)
        if is_seeded is not None:
            draws += 1
            unseeded += not is_seeded
    return {"random_calls": draws, "unseeded": unseeded}


# Where a call takes a seed: the first argument, or a keyword by its name.
SeedPlace = tuple[Literal["arg"], Literal[0]] | tuple[Literal["kw"], str]


def seeded_families(called: Iterable[str | None]) -> frozenset[str]:
    """The families the calls named *called* seed for every later draw."""
    return frozenset(
        SEED_STATEMENTS[name]
        for name in called
        if name is not None and name in SEED_STATEMENTS
    )


def seed_places(
    call: ast.Call, name: str | None, names: Mapping[str, str]
) -> list[SeedPlace] | None:
    """Where *call* takes a seed of its own; None for a call that takes none.

    A draw that leans on a module-level seed (``numpy.random.normal``) takes none.
    """
    if name is None:
        if _method(call, names) == "sample":  # DataFrame.sample
            return [("kw", "random_state")]
        return None
    if name in _SEED_KEYWORDS:
        return [("kw", key) for key in _SEED_KEYWORDS[name]]
    module, _, function = name.rpartition(".")
    if module == "numpy.random" and (
        function == "default_rng" or function[:1].isupper()
    ):
        # A generator, a bit generator, a RandomState: seeded by their argument.
        return [("arg", 0)] if call.args else [("kw", "seed")]
    if name == "random.Random":
        return [("arg", 0)]
    return None


def seed_family(
    call: ast.Call, name: str | None, names: Mapping[str, str]
) -> Literal["numpy", "random"] | None:
    """The module-level seed a draw leans on; None for a call that leans on none."""
    if name is None or seed_places(call, name, names) is not None:
        return None
    module, _, function = name.rpartition(".")
    if module == "numpy.random" and function != "seed":
        return "numpy"
    if module == "random" and function in _STDLIB_DRAWS:
        return "random"
    return None


def seed_at(call: ast.Call, place: SeedPlace) -> ast.expr | None:
    """The expression *call* passes at *place*; None when it passes none."""
    if place[0] == "arg":
        return call.args[0] if call.args else None
    return _keyword(call, place[1])


def _seeded(
    call: ast.Call,
    name: str | None,
    names: Mapping[str, str],
    seeded_families: Set[str],
) -> bool | None:
    """Whether *call* draws with a seed; None for a call that draws nothing.

    A draw from a generator the code made (``rng.normal``) is no call here:
    the call that made the generator is, and passes the seed or not.
    """
    places = seed_places(call, name, names)
    if places is not None:
        return any(not is_none(seed_at(call, place)) for place in places)
    family = seed_family(call, name, names)
    return None if family is None else family in seeded_families


Reader = Callable[[_Code], Observed | None]
# Each kind, the counts that break it when not 0, and its reader.
_READERS: tuple[tuple[str, tuple[str, ...], Reader], ...] = (
    ("join_cardinality", ("unvalidated",), _joins),
    ("expanding_steps", ("without_expansion",), _expansions),
    ("no_try", ("try_blocks",), _tries),
    ("tracked_row_drops", ("untracked_drops",), _drops),
    ("seeded_random", ("unseeded",), _draws),
)
