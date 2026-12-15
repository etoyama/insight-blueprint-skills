"""Layer B, the part that reads the code of the notebook (Epic 41, Story 41.4).

The code is read with ``ast`` and never run.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from insight_blueprint.models.run import (
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
)
from skills._shared.invariants_code import code_results

held, broken, not_checkable = (
    InvariantOutcome.held,
    InvariantOutcome.broken,
    InvariantOutcome.not_checkable,
)

IMPORTS = """\
import json
import random
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.random import default_rng
from scipy import stats
from sklearn.model_selection import train_test_split

from insight_blueprint.lineage import LineageSession, export_lineage_as_mermaid, tracked_pipe
"""


def _notebook(
    prep: str = "df_clean = raw_df",
    analysis: str = "results = {}",
    load: str = "raw_df = pd.read_csv('d.csv')",
    imports: str = IMPORTS,
) -> str:
    cells = {
        "imports": imports,
        "data_load": load
        + "\nsession = LineageSession(name='H01-analysis', design_id='H01')",
        "data_prep": prep,
        "analysis": analysis,
        "viz": "figure_manifest = []",
        "verdict": "verdict = {'metrics': results.get('metrics', {})}",
        "lineage": "export_lineage_as_mermaid(session, project_path='.')",
    }
    body = "\n\n".join(f"# %% {name}\n{code}" for name, code in cells.items())
    return f'"""H01 — t\n\n- Design ID: H01\n"""\n\n{body}\n'


def _one(notebook: str, kind: str) -> InvariantResult:
    [result] = [r for r in code_results(notebook) if r.kind == kind]
    return result


def test_a_clean_notebook_holds_every_invariant_of_the_code() -> None:
    results = code_results(_notebook())
    assert [r.kind for r in results] == [
        "join_cardinality",
        "expanding_steps",
        "no_try",
        "tracked_row_drops",
        "seeded_random",
    ]
    assert all(r.layer is InvariantLayer.B for r in results)
    assert all(r.outcome is held for r in results), results
    assert {r.label for r in results} == {""}


def test_the_results_are_the_same_however_often_the_code_is_read() -> None:
    notebook = _notebook(analysis="x = df_clean.merge(o)\nresults = {}")
    assert code_results(notebook) == code_results(notebook)


def test_code_that_does_not_parse_is_not_checkable() -> None:
    results = code_results(_notebook(analysis="results = {"))
    assert {r.outcome for r in results} == {not_checkable}
    assert all(r.observed == {} for r in results)


def test_the_code_of_the_notebook_is_never_run(tmp_path: Path) -> None:
    written = tmp_path / "ran.txt"
    code_results(_notebook(analysis=f"open({str(written)!r}, 'w').write('x')"))
    assert not written.exists()


# --- join_cardinality --------------------------------------------------------


@pytest.mark.parametrize("validate", ["1:1", "m:1", "one_to_one", "many_to_one"])
def test_a_merge_that_validates_one_side_holds(validate: str) -> None:
    code = f"df_clean = raw_df.merge(o, on='k', validate='{validate}')"
    result = _one(_notebook(prep=code), "join_cardinality")
    assert result.outcome is held
    assert result.observed == {"joins": 1, "unvalidated": 0}


@pytest.mark.parametrize(
    "call",
    [
        "raw_df.merge(o, on='k')",
        "raw_df.merge(o, on='k', validate='1:m')",
        "raw_df.merge(o, on='k', validate='m:m')",
        "raw_df.merge(o, on='k', validate=kind)",
        "pd.merge(raw_df, o, on='k')",
    ],
)
def test_a_merge_that_does_not_validate_one_side_breaks(call: str) -> None:
    result = _one(_notebook(prep=f"df_clean = {call}"), "join_cardinality")
    assert result.outcome is broken
    assert result.observed == {"joins": 1, "unvalidated": 1}


def test_pd_merge_with_validate_holds() -> None:
    code = "df_clean = pd.merge(raw_df, o, on='k', validate='m:1')"
    assert _one(_notebook(prep=code), "join_cardinality").outcome is held


def test_a_merge_in_the_data_load_cell_is_read_too() -> None:
    load = "a = pd.read_csv('a.csv')\nraw_df = a.merge(pd.read_csv('b.csv'), on='k')"
    assert _one(_notebook(load=load), "join_cardinality").outcome is broken


def test_a_notebook_with_no_merge_holds_with_no_join() -> None:
    result = _one(_notebook(), "join_cardinality")
    assert result.observed == {"joins": 0, "unvalidated": 0}


# --- no_try ------------------------------------------------------------------


def test_a_try_in_the_analysis_cell_breaks() -> None:
    code = "try:\n    results = {}\nexcept Exception:\n    results = {}"
    result = _one(_notebook(analysis=code), "no_try")
    assert result.outcome is broken
    assert result.observed == {"try_blocks": 1}


def test_a_try_inside_a_function_of_data_prep_breaks() -> None:
    code = (
        "def clean(df):\n    try:\n        return df.astype(int)\n"
        "    except ValueError:\n        return df\n"
        "df_clean = raw_df.pipe(tracked_pipe(clean, reason='r', session=session))"
    )
    assert _one(_notebook(prep=code), "no_try").outcome is broken


def test_a_try_in_the_imports_cell_is_outside_the_cells_read() -> None:
    imports = (
        IMPORTS + "try:\n    import pyarrow\nexcept ImportError:\n    pyarrow = None\n"
    )
    assert _one(_notebook(imports=imports), "no_try").outcome is held


def test_a_notebook_whose_cells_differ_from_the_contract_is_not_checkable_for_try() -> (
    None
):
    notebook = _notebook().replace("# %% viz", "# %% plots")
    assert _one(notebook, "no_try").outcome is not_checkable
    assert _one(notebook, "tracked_row_drops").outcome is not_checkable
    # The whole file is still read for the joins and the seeds.
    assert _one(notebook, "join_cardinality").outcome is held


# --- tracked_row_drops -------------------------------------------------------


@pytest.mark.parametrize(
    "call",
    [
        "raw_df.drop_duplicates()",
        "raw_df.dropna()",
        "raw_df.head(100)",
        "raw_df.tail(100)",
        "raw_df.nlargest(5, 'x')",
        "raw_df.nsmallest(5, 'x')",
        "raw_df.query('x > 0')",
    ],
)
def test_a_call_that_drops_rows_outside_tracked_pipe_breaks(call: str) -> None:
    result = _one(_notebook(prep=f"df_clean = {call}"), "tracked_row_drops")
    assert result.outcome is broken
    assert result.observed == {"untracked_drops": 1}


def test_a_drop_inside_a_function_passed_to_tracked_pipe_holds() -> None:
    code = (
        "def dedupe(df):\n    return df.drop_duplicates()\n"
        "df_clean = raw_df.pipe(tracked_pipe(dedupe, reason='r', session=session))"
    )
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is held


def test_a_drop_inside_a_lambda_passed_to_tracked_pipe_holds() -> None:
    code = (
        "df_clean = raw_df.pipe(tracked_pipe(lambda df: df.dropna(), "
        "reason='r', session=session))"
    )
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is held


def test_a_drop_after_tracked_pipe_breaks() -> None:
    code = (
        "def keep(df):\n    return df\n"
        "df_clean = raw_df.pipe(tracked_pipe(keep, reason='r', session=session)).dropna()"
    )
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is broken


def test_a_drop_in_a_function_no_tracked_pipe_takes_breaks() -> None:
    code = "def clean(df):\n    return df.dropna()\ndf_clean = clean(raw_df)"
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is broken


def test_a_drop_that_is_only_printed_holds() -> None:
    code = "print(raw_df.head())\ndf_clean = raw_df"
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is held


def test_a_drop_written_alone_to_show_rows_holds() -> None:
    code = "raw_df.head()\ndf_clean = raw_df"
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is held


def test_a_drop_in_place_written_alone_breaks() -> None:
    code = "raw_df.dropna(inplace=True)\ndf_clean = raw_df"
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is broken


@pytest.mark.parametrize(
    "code",
    [
        "a = df_clean.query('g == 1')['y'].mean()\nresults = {}",
        "x = df_clean['y'].dropna()\nresults = {}",
        "top = df_clean.nlargest(10, 'y')\nresults = {}",
    ],
)
def test_a_drop_after_data_prep_is_not_counted(code: str) -> None:
    # Layer E holds the denominator to the named step (Decision of Story 41.4).
    assert _one(_notebook(analysis=code), "tracked_row_drops").outcome is held


def test_a_drop_in_the_data_load_cell_is_outside_the_cells_read() -> None:
    load = "raw_df = pd.read_csv('d.csv').drop_duplicates()"
    assert _one(_notebook(load=load), "tracked_row_drops").outcome is held


# --- seeded_random -----------------------------------------------------------


@pytest.mark.parametrize(
    "call",
    [
        "np.random.default_rng()",
        "default_rng()",
        "np.random.default_rng(None)",
        "np.random.normal(0, 1, 10)",
        "random.shuffle(items)",
        "df_clean.sample(n=10)",
        "df_clean.sample(n=10, random_state=None)",
        "train_test_split(df_clean)",
        "stats.bootstrap((x,), np.mean)",
    ],
)
def test_a_draw_without_a_seed_breaks(call: str) -> None:
    result = _one(_notebook(analysis=f"r = {call}\nresults = {{}}"), "seeded_random")
    assert result.outcome is broken
    assert result.observed == {"random_calls": 1, "unseeded": 1}


@pytest.mark.parametrize(
    "code",
    [
        "r = np.random.default_rng(42)",
        "r = default_rng(seed=7)",
        "np.random.seed(0)\nr = np.random.normal(0, 1, 10)",
        "random.seed(1)\nrandom.shuffle(items)",
        "r = df_clean.sample(n=10, random_state=0)",
        "r = train_test_split(df_clean, random_state=1)",
        "r = stats.bootstrap((x,), np.mean, rng=np.random.default_rng(3))",
    ],
)
def test_a_draw_with_a_seed_holds(code: str) -> None:
    result = _one(_notebook(analysis=code + "\nresults = {}"), "seeded_random")
    assert result.outcome is held


def test_a_draw_from_a_seeded_generator_is_no_call_to_seed() -> None:
    code = "rng = np.random.default_rng(42)\nr = rng.normal(0, 1, 10)\nresults = {}"
    result = _one(_notebook(analysis=code), "seeded_random")
    assert result.observed == {"random_calls": 1, "unseeded": 0}


def test_a_notebook_that_draws_nothing_holds_with_no_call() -> None:
    result = _one(_notebook(), "seeded_random")
    assert result.observed == {"random_calls": 0, "unseeded": 0}


# --- the counted join and the step that adds rows (Story 41.3's calls) -------

EXPAND = "df_clean = raw_df.pipe(tracked_pipe({f}, reason='r', session=session, expands=True))"


@pytest.mark.parametrize("expect", ["1:1", "m:1"])
def test_a_counted_join_that_expects_one_side_holds(expect: str) -> None:
    code = (
        "def add(df):\n"
        f"    return session.merge(df, groups, on='g', expect='{expect}')\n"
        "df_clean = raw_df.pipe(tracked_pipe(add, reason='r', session=session))"
    )
    result = _one(_notebook(prep=code), "join_cardinality")
    assert result.outcome is held
    assert result.observed == {"joins": 1, "unvalidated": 0}


def test_a_counted_join_without_expect_breaks() -> None:
    code = "df_clean = session.merge(raw_df, groups, on='g')"
    assert _one(_notebook(prep=code), "join_cardinality").outcome is broken


@pytest.mark.parametrize(
    "join",
    [
        "session.merge(df, items, on='k', expect='m:m')",
        "df.merge(items, on='k', validate='m:m')",
        "df.merge(items, on='k', validate='many_to_many')",
    ],
)
def test_a_many_to_many_join_holds_inside_a_step_that_adds_rows(join: str) -> None:
    code = f"def explode_items(df):\n    return {join}\n" + EXPAND.format(
        f="explode_items"
    )
    notebook = _notebook(prep=code)
    assert _one(notebook, "join_cardinality").outcome is held
    assert _one(notebook, "expanding_steps").observed == {
        "expanding_steps": 1,
        "without_expansion": 0,
    }


@pytest.mark.parametrize(
    "join",
    [
        "session.merge(df, items, on='k', expect='m:m')",
        "df.merge(items, on='k', validate='m:m')",
    ],
)
def test_a_many_to_many_join_breaks_outside_a_step_that_adds_rows(join: str) -> None:
    code = (
        f"def add(df):\n    return {join}\n"
        "df_clean = raw_df.pipe(tracked_pipe(add, reason='r', session=session))"
    )
    assert _one(_notebook(prep=code), "join_cardinality").outcome is broken


@pytest.mark.parametrize(
    "body",
    [
        "df.explode('items')",
        "pd.concat([df, df])",
        "df.merge(o, on='k', validate='m:1')",
    ],
)
def test_a_step_that_adds_rows_by_a_join_an_explode_or_a_concat_holds(
    body: str,
) -> None:
    code = f"def grow(df):\n    return {body}\n" + EXPAND.format(f="grow")
    result = _one(_notebook(prep=code), "expanding_steps")
    assert result.outcome is held


def test_a_step_that_says_it_adds_rows_with_no_way_to_add_them_breaks() -> None:
    code = "def grow(df):\n    return df.dropna()\n" + EXPAND.format(f="grow")
    result = _one(_notebook(prep=code), "expanding_steps")
    assert result.outcome is broken
    assert result.observed == {"expanding_steps": 1, "without_expansion": 1}


def test_a_lambda_that_adds_rows_is_read_too() -> None:
    code = EXPAND.format(f="lambda df: df.explode('items')")
    assert _one(_notebook(prep=code), "expanding_steps").outcome is held


def test_a_step_whose_function_the_notebook_does_not_define_breaks() -> None:
    # The reason the rows grow must be in the code the analyst reads.
    code = EXPAND.format(f="grow")
    assert _one(_notebook(prep=code), "expanding_steps").outcome is broken


def test_a_notebook_with_no_step_that_adds_rows_holds_with_none() -> None:
    result = _one(_notebook(), "expanding_steps")
    assert result.observed == {"expanding_steps": 0, "without_expansion": 0}


# --- what the review found ---------------------------------------------------


@pytest.mark.parametrize("base", ["np", "df"])
def test_a_chain_of_a_thousand_attributes_does_not_stop_the_run(base: str) -> None:
    notebook = _notebook(analysis=f"x = {base}" + ".a" * 1000 + "()\nresults = {}")
    results = code_results(notebook)
    assert len(results) == 5


def test_a_step_assigned_as_a_lambda_is_tracked() -> None:
    code = (
        "step = lambda df: df.dropna()\n"
        "df_clean = raw_df.pipe(tracked_pipe(step, reason='r', session=session))"
    )
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is held


def test_a_step_that_adds_rows_assigned_as_a_lambda_is_read() -> None:
    code = "grow = lambda df: df.explode('items')\n" + EXPAND.format(f="grow")
    assert _one(_notebook(prep=code), "expanding_steps").outcome is held


def test_a_helper_a_step_calls_is_part_of_the_step() -> None:
    code = (
        "def _clean(df):\n    return df.drop_duplicates()\n"
        "def drop_nulls(df):\n    return _clean(df).dropna()\n"
        "df_clean = raw_df.pipe(tracked_pipe(drop_nulls, reason='r', session=session))"
    )
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is held


def test_a_step_passed_through_partial_is_tracked() -> None:
    code = (
        "from functools import partial\n"
        "def keep(df, c):\n    return df.dropna(subset=c)\n"
        "df_clean = raw_df.pipe(tracked_pipe(partial(keep, c=['x']), reason='r', session=session))"
    )
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is held


def test_a_helper_no_step_calls_is_still_read() -> None:
    code = "def _clean(df):\n    return df.drop_duplicates()\ndf_clean = _clean(raw_df)"
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is broken


def test_a_many_to_many_join_in_a_helper_of_a_step_that_adds_rows_holds() -> None:
    code = (
        "def _join(d):\n    return session.merge(d, items, on='k', expect='m:m')\n"
        "def grow(df):\n    return _join(df)\n" + EXPAND.format(f="grow")
    )
    notebook = _notebook(prep=code)
    assert _one(notebook, "join_cardinality").outcome is held
    assert _one(notebook, "expanding_steps").outcome is held


def test_a_step_that_adds_rows_through_partial_is_read() -> None:
    code = (
        "from functools import partial\n"
        "def grow(df, how):\n    return df.merge(items, on='k', validate='m:m', how=how)\n"
        + EXPAND.format(f="partial(grow, how='left')")
    )
    notebook = _notebook(prep=code)
    assert _one(notebook, "join_cardinality").outcome is held
    assert _one(notebook, "expanding_steps").outcome is held


def test_a_step_a_factory_makes_is_not_read_as_its_argument() -> None:
    # make('a') returns a function the code cannot name: 'a' is no step.
    code = (
        "def a(df):\n    return df.dropna()\n"
        "df_clean = raw_df.pipe(tracked_pipe(make(a), reason='r', session=session))\n"
        "df_clean = a(df_clean)"
    )
    assert _one(_notebook(prep=code), "tracked_row_drops").outcome is broken
