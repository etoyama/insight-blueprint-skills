"""Structure tests for the lineage calls the notebook contract shows (data_load to analysis).

The contract once said only "every transform via ``tracked_pipe(...)``". A generator
guessed ``tracked_pipe(df, session, fn, name=...)`` and the notebook died in the data_prep cell with
a ``TypeError``. These tests hold the contract's examples to the real signatures, so the
examples cannot drift from ``insight_blueprint.lineage``.
"""

from __future__ import annotations

import ast
import inspect
import re
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest

from insight_blueprint.lineage import LineageSession, channel, tracked_pipe
from tests.skills._markdown import section, table_row, unwrap
from tests.skills.test_skill_structure import SKILLS_DIR

CONTRACT = SKILLS_DIR / "analysis-notebook" / "references" / "notebook-contract.md"
HEADING = "## Lineage calls"


def _example() -> str:
    block = section(CONTRACT.read_text(encoding="utf-8"), HEADING)
    fenced = re.search(r"```python\n(.*?)```", block, re.DOTALL)
    assert fenced, f"{HEADING} holds a python block"
    return fenced.group(1)


def _calls(name: str) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(ast.parse(_example()))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == name
    ]


@pytest.mark.parametrize(
    ("name", "target"),
    [("LineageSession", LineageSession), ("tracked_pipe", tracked_pipe)],
)
def test_each_example_call_binds_to_the_real_signature(
    name: str, target: Callable[..., object]
) -> None:
    calls = _calls(name)
    assert calls, f"the example calls {name}"
    signature = inspect.signature(target)
    for call in calls:
        args = [object() for _ in call.args]
        kwargs = {kw.arg: object() for kw in call.keywords if kw.arg}
        signature.bind(*args, **kwargs)


def _session_calls(method: str) -> list[ast.Call]:
    return [
        node
        for node in ast.walk(ast.parse(_example()))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "session"
        and node.func.attr == method
    ]


@pytest.mark.parametrize("method", ["merge", "mark", "close"])
def test_each_example_call_on_the_session_binds_to_the_real_method(method: str) -> None:
    calls = _session_calls(method)
    assert calls, f"the example calls session.{method}"
    signature = inspect.signature(getattr(LineageSession, method))
    for call in calls:
        args = [object() for _ in call.args]
        kwargs = {kw.arg: object() for kw in call.keywords if kw.arg}
        signature.bind(object(), *args, **kwargs)


def test_the_closing_call_names_the_three_tables_of_the_notebook() -> None:
    """The notebook cannot hand another table to be checked (Epic 41 US-3 AC 3)."""
    (call,) = _session_calls("close")
    assert not call.args
    passed = {kw.arg: kw.value for kw in call.keywords}
    assert set(passed) == {"raw_df", "df_clean", "results"}
    assert all(isinstance(v, ast.Name) and v.id == k for k, v in passed.items())


def test_the_example_runs_and_records_each_step(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(channel.RUN_DIR_ENV, str(tmp_path))
    namespace: dict[str, object] = {
        "pd": pd,
        "LineageSession": LineageSession,
        "tracked_pipe": tracked_pipe,
        "raw_df": pd.DataFrame({"x": [1.0, None, 3.0], "branch_id": [1, 1, 2]}),
        "branches": pd.DataFrame({"branch_id": [1, 2], "branch": ["main", "annex"]}),
        "results": {"hypothesis_direction": "supported", "metrics": {}},
    }
    exec(_example(), namespace)  # noqa: S102 — the contract's own example, not input
    session = namespace["session"]
    assert isinstance(session, LineageSession)
    assert len(session.steps) == len(_calls("tracked_pipe"))
    assert len(session.joins) == len(_session_calls("merge"))
    assert session.steps[-1].mark == "denominator"
    df_clean = namespace["df_clean"]
    assert isinstance(df_clean, pd.DataFrame)
    capture = channel.read_capture(tmp_path)
    assert capture is not None, "the closing call hands the capture over"
    assert capture.clean_rows == len(df_clean)
    assert capture.hypothesis_direction == "supported"


class TestTheRulesOfTheLineageCalls:
    """What the contract tells a generator beside the example (Epic 41, Story 41.3)."""

    def _rules(self) -> str:
        return unwrap(section(CONTRACT.read_text(encoding="utf-8"), HEADING))

    def test_a_join_goes_through_the_merge_of_the_session(self) -> None:
        rules = self._rules()
        assert "`session.merge`" in rules
        for expect in ('"1:1"', '"m:1"', '"m:m"'):
            assert expect in rules
        assert "never raises" in rules

    def test_a_step_says_its_table_and_whether_it_adds_rows(self) -> None:
        rules = self._rules()
        assert "`table=`" in rules
        assert "`expands=True`" in rules

    def test_only_the_denominator_step_is_named(self) -> None:
        assert '`session.mark("denominator")`' in self._rules()

    def test_the_closing_call_is_never_caught_and_chooses_nothing(self) -> None:
        rules = self._rules()
        assert "last line of the `lineage` cell" in rules
        assert "never in a `try`" in rules
        assert "takes no key, no column and no other table" in rules
        assert "reads no data source" in rules

    def test_a_break_is_recorded_and_does_not_stop_the_run(self) -> None:
        rules = self._rules()
        assert "does not stop the run" in rules
        assert "not checkable" in rules

    def test_rows_are_dropped_in_data_prep_through_a_tracked_step(self) -> None:
        """The checks count the rows a step of data_prep dropped, and no other."""
        rules = self._rules()
        assert (
            "Drop missing values and duplicates in `data_prep`, through `tracked_pipe`"
            in rules
        )
        assert "`dropna`" in rules and "`drop_duplicates`" in rules

    def test_the_lineage_cell_holds_the_closing_call(self) -> None:
        cells = section(CONTRACT.read_text(encoding="utf-8"), "## Cells")
        assert "session.close(" in " ".join(table_row(cells, "`lineage`"))
