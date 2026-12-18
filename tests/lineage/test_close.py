"""LineageSession.close: the closing call of a notebook (Epic 41, Story 41.3)."""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")

from insight_blueprint.lineage import channel  # noqa: E402
from insight_blueprint.lineage.tracker import LineageSession, tracked_pipe  # noqa: E402
from insight_blueprint.models.design import DataScope  # noqa: E402
from insight_blueprint.models.run import InvariantOutcome  # noqa: E402


@pytest.fixture
def run_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv(channel.RUN_DIR_ENV, str(tmp_path))
    return tmp_path


def _declare(run_dir: Path, **more: object) -> None:
    scope = DataScope.model_validate(
        {"population": "p", "grain": "g", "denominator": "d"} | more
    )
    channel.write_declared(run_dir, scope)


def test_close_takes_these_three_keywords_and_nothing_else() -> None:
    parameters = inspect.signature(LineageSession.close).parameters
    assert [(p.name, p.kind) for p in list(parameters.values())[1:]] == [
        ("raw_df", inspect.Parameter.KEYWORD_ONLY),
        ("df_clean", inspect.Parameter.KEYWORD_ONLY),
        ("results", inspect.Parameter.KEYWORD_ONLY),
    ]


def test_close_hands_over_steps_counts_and_the_direction(run_dir: Path) -> None:
    session = LineageSession()
    raw = pd.DataFrame({"a": [1, 2, 3, None]})
    clean = raw.pipe(
        tracked_pipe(lambda d: d.dropna(), reason="secret reason", session=session)
    )
    left = pd.DataFrame({"k": [1, 1]})
    session.merge(left, left, on="k", expect="1:1")
    capture = session.close(
        raw_df=raw, df_clean=clean, results={"hypothesis_direction": "supported"}
    )
    assert channel.read_capture(run_dir) == capture
    assert (capture.raw_rows, capture.clean_rows) == (4, 3)
    assert capture.hypothesis_direction == "supported"
    (step,) = capture.steps
    assert (step.rows_before, step.rows_after, step.function_name) == (4, 3, "<lambda>")
    assert "secret reason" not in capture.model_dump_json()
    assert [j.expect for j in capture.joins] == ["1:1"]


@pytest.mark.parametrize(
    "results",
    [
        None,
        {},
        {"hypothesis_direction": "maybe"},
        "supported",
        [],
        {"hypothesis_direction": pd.Series(["supported"])},
    ],
)
def test_a_direction_that_is_not_one_of_the_three_words_is_left_out(
    run_dir: Path, results: object
) -> None:
    capture = LineageSession().close(raw_df=None, df_clean=None, results=results)
    assert capture.hypothesis_direction is None


def test_a_table_without_a_length_gives_no_count(run_dir: Path) -> None:
    capture = LineageSession().close(raw_df=object(), df_clean=None, results={})
    assert capture.raw_rows is None and capture.clean_rows is None


def test_a_function_name_that_does_not_fit_is_left_out(run_dir: Path) -> None:
    session = LineageSession()

    class Pipe:
        __name__ = "has space"

        def __call__(self, df: object) -> object:
            return df

    tracked_pipe(Pipe(), reason="r", session=session)([1])  # type: ignore[arg-type]
    capture = session.close(raw_df=[1], df_clean=[1], results={})
    assert capture.steps[0].function_name == ""


def test_close_evaluates_the_declared_invariants(run_dir: Path) -> None:
    _declare(run_dir, grain_keys=["a"])
    df = pd.DataFrame({"a": [1, 1]})
    capture = LineageSession().close(raw_df=df, df_clean=df, results={})
    by = {(r.kind, r.label): r.outcome for r in capture.declared}
    assert by[("grain_unique", "")] is InvariantOutcome.broken
    assert by[("grain_no_missing", "a")] is InvariantOutcome.held
    assert by[("value_range", "")] is InvariantOutcome.not_checkable


def test_without_the_command_nothing_is_written_and_nothing_is_declared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(channel.RUN_DIR_ENV, raising=False)
    capture = LineageSession().close(raw_df=None, df_clean=None, results={})
    assert {r.outcome for r in capture.declared} == {InvariantOutcome.not_checkable}


def test_another_table_than_the_one_the_notebook_holds_breaks(
    run_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    main = sys.modules["__main__"]
    mine = pd.DataFrame({"a": [1]})
    monkeypatch.setattr(main, "raw_df", mine, raising=False)
    monkeypatch.setattr(main, "df_clean", mine, raising=False)
    handed = pd.DataFrame({"a": [1]})
    capture = LineageSession().close(raw_df=mine, df_clean=handed, results={})
    broken = [
        r for r in capture.declared if r.kind == "close_reads_the_notebook_tables"
    ]
    assert [(r.label, r.outcome) for r in broken] == [
        ("df_clean", InvariantOutcome.broken)
    ]


def test_the_same_tables_do_not_break(
    run_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    main = sys.modules["__main__"]
    mine = pd.DataFrame({"a": [1]})
    monkeypatch.setattr(main, "raw_df", mine, raising=False)
    monkeypatch.setattr(main, "df_clean", mine, raising=False)
    capture = LineageSession().close(raw_df=mine, df_clean=mine, results={})
    assert all(r.kind != "close_reads_the_notebook_tables" for r in capture.declared)


def test_the_lineage_package_imports_without_pandas() -> None:
    import subprocess

    done = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; sys.modules['pandas'] = None; import insight_blueprint.lineage",
        ],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr
