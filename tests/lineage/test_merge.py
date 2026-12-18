"""LineageSession.merge: a join that counts instead of raising (Epic 41, Story 41.3)."""

from __future__ import annotations

import pytest

pd = pytest.importorskip("pandas")

from insight_blueprint.lineage.tracker import LineageSession  # noqa: E402


def _tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    left = pd.DataFrame({"k": [1, 1, 2, 3], "a": [1, 2, 3, 4]})
    right = pd.DataFrame({"k": [1, 2, 2], "b": [5, 6, 7]})
    return left, right


def test_merge_returns_the_pandas_merge_and_counts_the_join() -> None:
    session = LineageSession()
    left, right = _tables()
    merged = session.merge(left, right, on="k", expect="m:1")
    assert merged.equals(left.merge(right, on="k", how="inner"))
    (join,) = session.joins
    assert (join.rows_left, join.rows_after) == (4, len(merged))
    assert join.expect == "m:1"
    assert join.duplicated_left_keys == 2  # the two rows with k == 1
    assert join.duplicated_right_keys == 2  # the two rows with k == 2


def test_a_join_that_breaks_its_expectation_still_returns_a_table() -> None:
    session = LineageSession()
    left, right = _tables()
    # 1:1 does not hold, and no MergeError stops the notebook.
    assert len(session.merge(left, right, on="k", expect="1:1")) == 4


def test_merge_takes_a_list_of_keys_and_a_how() -> None:
    session = LineageSession()
    left = pd.DataFrame({"k": [1, 1], "j": [1, 2], "a": [1, 2]})
    right = pd.DataFrame({"k": [1], "j": [1], "b": [3]})
    merged = session.merge(left, right, on=["k", "j"], how="left", expect="1:1")
    assert len(merged) == 2
    assert session.joins[0].duplicated_left_keys == 0


def test_merge_refuses_an_expectation_not_in_the_list() -> None:
    session = LineageSession()
    left, right = _tables()
    with pytest.raises(ValueError, match="expect"):
        session.merge(left, right, on="k", expect="1:m")  # type: ignore[arg-type]
    assert session.joins == ()


def test_joins_is_a_tuple_in_the_order_of_the_calls() -> None:
    session = LineageSession()
    left, right = _tables()
    session.merge(left, right, on="k", expect="m:m")
    session.merge(left, right, on="k", expect="1:1")
    assert isinstance(session.joins, tuple)
    assert [j.expect for j in session.joins] == ["m:m", "1:1"]
