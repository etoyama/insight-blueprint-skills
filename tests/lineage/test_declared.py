"""Layer C: the invariants a design declares, evaluated on the tables the notebook holds."""

from __future__ import annotations

import sys
from datetime import date, datetime

import pytest

pd = pytest.importorskip("pandas")

from insight_blueprint.lineage.declared import evaluate_declared  # noqa: E402
from insight_blueprint.models.design import DataScope  # noqa: E402
from insight_blueprint.models.run import (  # noqa: E402
    DECLARED_KINDS,
    CapturedStep,
    InvariantLayer,
    InvariantOutcome,
    InvariantResult,
)

HELD = InvariantOutcome.held
BROKEN = InvariantOutcome.broken
NOT_CHECKABLE = InvariantOutcome.not_checkable


def _scope(**more: object) -> DataScope:
    base = {"population": "p", "grain": "g", "denominator": "d"}
    return DataScope.model_validate(base | more)


def _step(
    before: int,
    after: int,
    *,
    cell: str = "",
    table: str = "",
    mark: str = "",
) -> CapturedStep:
    return CapturedStep(
        rows_before=before, rows_after=after, cell=cell, table=table, mark=mark
    )


def _run(
    scope: DataScope | None,
    df: object = None,
    *,
    raw_rows: int | None = 10,
    steps: tuple[CapturedStep, ...] = (),
    results: object = None,
) -> dict[str, list[InvariantResult]]:
    out = evaluate_declared(
        scope, df_clean=df, raw_rows=raw_rows, steps=steps, results=results
    )
    by_kind: dict[str, list[InvariantResult]] = {}
    for result in out:
        assert result.layer is InvariantLayer.C
        by_kind.setdefault(result.kind, []).append(result)
    return by_kind


def _only(by_kind: dict[str, list[InvariantResult]], kind: str) -> InvariantResult:
    (one,) = by_kind[kind]
    return one


class TestNothingDeclared:
    @pytest.mark.parametrize("scope", [None, _scope()])
    def test_every_kind_is_not_checkable_and_nothing_breaks(
        self, scope: DataScope | None
    ) -> None:
        out = evaluate_declared(
            scope, df_clean=pd.DataFrame(), raw_rows=0, steps=(), results={}
        )
        assert [r.kind for r in out] == list(DECLARED_KINDS)
        assert all(r.outcome is NOT_CHECKABLE for r in out)
        assert all(r.label == "" and r.observed == {} for r in out)

    def test_only_the_declared_kind_is_checked(self) -> None:
        df = pd.DataFrame({"a": [1, 1]})
        out = _run(_scope(grain_keys=["a"]), df)
        assert _only(out, "grain_unique").outcome is BROKEN
        assert _only(out, "value_range").outcome is NOT_CHECKABLE


DECLARATIONS: dict[str, dict[str, object]] = {
    "grain_keys": {"grain_keys": ["a"]},
    "period": {"period_column": "a", "period_start": date(2026, 1, 1)},
    "ranges": {"ranges": {"a": {"min": 0}}},
    "max_dropped_share": {"max_dropped_share": 0.5},
    "denominator_count": {"denominator_count": {"expected": 1, "tolerance": 0.0}},
}


class TestEachKindAnswersForItsOwnKeys:
    """DECLARED_KINDS is the one table of which kind reads which declared key."""

    @pytest.mark.parametrize("declared_as", sorted(DECLARATIONS))
    def test_declaring_a_key_checks_the_kinds_of_that_key_and_no_other(
        self, declared_as: str
    ) -> None:
        declaration = DECLARATIONS[declared_as]
        out = _run(_scope(**declaration), pd.DataFrame({"a": [1]}))
        checked = {k for k, rs in out.items() if rs[0].outcome is not NOT_CHECKABLE}
        expected = {
            kind
            for kind, keys in DECLARED_KINDS.items()
            if set(keys) & set(declaration)
        }
        assert checked == expected

    def test_a_kind_with_no_check_of_its_own_is_refused(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # A kind added to the table must not fall into another kind's check.
        monkeypatch.setitem(DECLARED_KINDS, "row_count", ("max_dropped_share",))
        with pytest.raises(KeyError):
            _run(_scope(max_dropped_share=0.5), pd.DataFrame())


class TestGrain:
    def test_a_repeated_column_name_breaks_like_the_other_checks(self) -> None:
        df = pd.DataFrame([[1, 2], [1, 3]], columns=["k", "k"])
        out = _run(_scope(grain_keys=["k"]), df)
        assert _only(out, "grain_unique").outcome is BROKEN
        assert _only(out, "grain_unique").observed == {}

    def test_unique_holds_when_no_key_repeats(self) -> None:
        df = pd.DataFrame({"a": [1, 2], "b": [1, 1]})
        result = _only(_run(_scope(grain_keys=["a", "b"]), df), "grain_unique")
        assert result.outcome is HELD
        assert result.label == ""
        assert result.observed == {"rows": 2, "duplicated": 0}

    def test_unique_counts_every_row_whose_key_another_row_has(self) -> None:
        df = pd.DataFrame({"a": [1, 1, 1, 2]})
        result = _only(_run(_scope(grain_keys=["a"]), df), "grain_unique")
        assert result.outcome is BROKEN
        assert result.observed == {"rows": 4, "duplicated": 3}

    def test_unique_reads_the_key_as_a_tuple(self) -> None:
        df = pd.DataFrame({"a": [1, 1], "b": [1, 2]})
        assert (
            _only(_run(_scope(grain_keys=["a", "b"]), df), "grain_unique").outcome
            is HELD
        )

    def test_no_missing_is_one_result_per_key_labelled_by_the_key(self) -> None:
        df = pd.DataFrame({"a": [1, None], "b": [1, 2]})
        results = _run(_scope(grain_keys=["a", "b"]), df)["grain_no_missing"]
        assert [(r.label, r.outcome) for r in results] == [("a", BROKEN), ("b", HELD)]
        assert results[0].observed == {"rows": 2, "missing": 1}


class TestPeriod:
    def _scope(self, **more: object) -> DataScope:
        return _scope(
            period_column="t",
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
            **more,
        )

    def _check(self, values: list[object]) -> InvariantResult:
        return _only(_run(self._scope(), pd.DataFrame({"t": values})), "period_within")

    def test_both_ends_are_inclusive(self) -> None:
        result = self._check(
            [datetime(2026, 1, 1), datetime(2026, 1, 31, 23, 59, 59, 999999)]
        )
        assert result.outcome is HELD
        assert result.label == "t"
        assert result.observed == {"rows": 2, "out_of_range": 0, "missing": 0}

    def test_the_next_day_at_midnight_is_outside(self) -> None:
        result = self._check([datetime(2026, 2, 1)])
        assert result.outcome is BROKEN and result.observed["out_of_range"] == 1

    def test_a_moment_before_the_start_is_outside(self) -> None:
        result = self._check([datetime(2025, 12, 31, 23, 59, 59)])
        assert result.outcome is BROKEN

    def test_nulls_are_missing_and_do_not_break(self) -> None:
        result = self._check([datetime(2026, 1, 5), None])
        assert result.outcome is HELD
        assert result.observed == {"rows": 2, "out_of_range": 0, "missing": 1}

    def test_a_tz_aware_column_is_read_by_its_wall_clock(self) -> None:
        # 23:59 on Jan 31 in +09:00 is Jan 31 14:59 UTC: the wall clock decides.
        late = pd.Timestamp("2026-01-31 23:59:00+09:00")
        early = pd.Timestamp("2026-01-01 00:00:00+09:00")
        assert self._check([late, early]).outcome is HELD
        assert (
            self._check([pd.Timestamp("2026-02-01 00:30:00+09:00")]).outcome is BROKEN
        )

    def test_a_text_column_is_parsed(self) -> None:
        assert self._check(["2026-01-15", "2026-01-31"]).outcome is HELD

    def test_a_text_column_may_mix_dates_and_moments(self) -> None:
        # The first value must not fix a format the later ones then fail.
        result = self._check(["2026-01-15", "2026-01-31 23:59:00", "2026-01-02T08:00"])
        assert result.outcome is HELD

    def test_a_text_column_with_mixed_offsets_is_read_by_its_wall_clock(self) -> None:
        # A zone with summer time writes two offsets in one column.
        result = self._check(
            [
                "2026-01-31T23:59:00-05:00",
                "2026-01-01T00:00:00-04:00",
                "2026-01-15T00:00:00Z",
            ]
        )
        assert result.outcome is HELD
        assert result.observed == {"rows": 3, "out_of_range": 0, "missing": 0}
        late = self._check(["2026-02-01T00:30:00-05:00", "2026-01-31T10:00:00+09:00"])
        assert late.observed["out_of_range"] == 1

    def test_a_text_that_is_not_iso_is_out_of_range(self) -> None:
        # 01/02/2026 reads as January or February by locale: it is not guessed.
        assert self._check(["2026-01-15", "01/02/2026"]).outcome is BROKEN

    def test_a_text_that_does_not_parse_is_out_of_range(self) -> None:
        result = self._check(["2026-01-15", "not a date"])
        assert result.outcome is BROKEN
        assert result.observed == {"rows": 2, "out_of_range": 1, "missing": 0}

    def test_an_open_end_bounds_one_side(self) -> None:
        only_start = _scope(period_column="t", period_start=date(2026, 1, 1))
        df = pd.DataFrame({"t": [datetime(2099, 1, 1)]})
        assert _only(_run(only_start, df), "period_within").outcome is HELD
        only_end = _scope(period_column="t", period_end=date(2026, 1, 31))
        df = pd.DataFrame({"t": [datetime(1999, 1, 1)]})
        assert _only(_run(only_end, df), "period_within").outcome is HELD
        df = pd.DataFrame({"t": [datetime(2026, 2, 1)]})
        assert _only(_run(only_end, df), "period_within").outcome is BROKEN


class TestRange:
    def _check(self, values: list[object], **bounds: float) -> InvariantResult:
        scope = _scope(ranges={"x": bounds})
        return _only(_run(scope, pd.DataFrame({"x": values})), "value_range")

    def test_both_bounds_are_inclusive(self) -> None:
        result = self._check([0, 10], min=0, max=10)
        assert result.outcome is HELD
        assert result.label == "x"
        assert result.observed == {"rows": 2, "out_of_range": 0, "missing": 0}

    def test_just_outside_breaks(self) -> None:
        assert self._check([-0.001], min=0, max=10).outcome is BROKEN
        assert self._check([10.001], min=0, max=10).outcome is BROKEN

    def test_an_open_end_is_not_a_bound(self) -> None:
        assert self._check([10**9], min=0).outcome is HELD
        assert self._check([-(10**9)], max=0).outcome is HELD

    def test_nan_is_missing_and_does_not_break(self) -> None:
        result = self._check([1.0, float("nan")], min=0, max=10)
        assert result.outcome is HELD and result.observed["missing"] == 1

    def test_text_is_converted_and_what_does_not_convert_is_out_of_range(self) -> None:
        assert self._check(["1", "2.5"], min=0, max=10).outcome is HELD
        result = self._check(["1", "abc"], min=0, max=10)
        assert result.outcome is BROKEN and result.observed["out_of_range"] == 1

    def test_one_result_per_column_in_the_declared_order(self) -> None:
        scope = _scope(ranges={"b": {"min": 0}, "a": {"max": 5}})
        df = pd.DataFrame({"a": [1], "b": [-1]})
        results = _run(scope, df)["value_range"]
        assert [(r.label, r.outcome) for r in results] == [("b", BROKEN), ("a", HELD)]


class TestDroppedShare:
    def _check(
        self, steps: tuple[CapturedStep, ...], limit: float, raw_rows: int | None = 10
    ) -> InvariantResult:
        scope = _scope(max_dropped_share=limit)
        return _only(
            _run(scope, pd.DataFrame(), raw_rows=raw_rows, steps=steps),
            "dropped_share",
        )

    def test_equal_to_the_limit_holds(self) -> None:
        result = self._check((_step(10, 7),), 0.3)
        assert result.outcome is HELD
        assert result.observed == {"rows_before": 10, "dropped": 3, "share": 0.3}

    def test_over_the_limit_breaks(self) -> None:
        assert self._check((_step(10, 6),), 0.3).outcome is BROKEN

    def test_steps_add_up_and_a_step_that_adds_rows_drops_none(self) -> None:
        steps = (_step(10, 8), _step(8, 12), _step(12, 11))
        assert self._check(steps, 1.0).observed["dropped"] == 3

    def test_steps_of_another_table_or_after_df_clean_are_not_counted(self) -> None:
        steps = (
            _step(10, 9, cell="data_prep"),
            _step(10, 1, table="orders"),
            _step(9, 1, cell="analysis"),
            _step(9, 1, cell="viz"),
            _step(9, 8, cell=""),
        )
        assert self._check(steps, 1.0).observed["dropped"] == 2

    def test_a_step_before_raw_df_is_not_counted(self) -> None:
        # raw_rows is counted after data_load: its steps are not rows of raw_df.
        steps = (_step(1000, 100, cell="data_load"), _step(100, 90, cell="data_prep"))
        result = self._check(steps, 0.5, raw_rows=100)
        assert result.outcome is HELD
        assert result.observed == {"rows_before": 100, "dropped": 10, "share": 0.1}

    def test_a_data_load_step_after_raw_df_is_counted(self) -> None:
        # raw_df holds 100 rows; the steps that follow it drop 85 of them.
        steps = (
            _step(100, 50, cell="data_load"),
            _step(50, 25, cell="data_load"),
            _step(25, 15, cell="data_prep"),
        )
        result = self._check(steps, 0.5, raw_rows=100)
        assert result.outcome is BROKEN
        assert result.observed == {"rows_before": 100, "dropped": 85, "share": 0.85}

    def test_data_load_steps_count_from_the_one_that_starts_at_raw_df(self) -> None:
        steps = (
            _step(1000, 100, cell="data_load"),  # made raw_df
            _step(100, 60, cell="data_load"),  # ran on raw_df
            _step(60, 50, cell="data_prep"),
        )
        result = self._check(steps, 0.5, raw_rows=100)
        assert result.observed["dropped"] == 50

    def test_a_step_of_a_cell_the_contract_does_not_name_is_counted(self) -> None:
        # Else a notebook drops rows unseen by naming a cell of its own.
        steps = (_step(4, 3, cell="data_prep"), _step(3, 1, cell="outliers"))
        result = self._check(steps, 0.3, raw_rows=4)
        assert result.outcome is BROKEN and result.observed["dropped"] == 3

    def test_no_raw_rows_share_is_zero(self) -> None:
        result = self._check((), 0.0, raw_rows=0)
        assert result.outcome is HELD and result.observed["share"] == 0.0

    def test_no_raw_rows_known_breaks(self) -> None:
        result = self._check((), 0.5, raw_rows=None)
        assert result.outcome is BROKEN and result.observed == {}


class TestDenominator:
    SCOPE = _scope(denominator_count={"expected": 1000, "tolerance": 0.05})

    def _from_step(self, count: int) -> InvariantResult:
        steps = (_step(5000, count, mark="denominator"),)
        return _only(_run(self.SCOPE, pd.DataFrame(), steps=steps), "denominator_count")

    @pytest.mark.parametrize("count", [950, 1000, 1050])
    def test_the_edges_hold(self, count: int) -> None:
        result = self._from_step(count)
        assert result.outcome is HELD and result.observed == {"count": count}

    @pytest.mark.parametrize("count", [949, 1051])
    def test_just_outside_breaks(self, count: int) -> None:
        assert self._from_step(count).outcome is BROKEN

    def test_the_last_marked_step_counts(self) -> None:
        steps = (
            _step(10, 1, mark="denominator"),
            _step(10, 1000, mark="denominator"),
            _step(1000, 5),
        )
        out = _run(self.SCOPE, pd.DataFrame(), steps=steps)
        assert _only(out, "denominator_count").outcome is HELD

    def _from_metrics(self, metrics: object) -> InvariantResult:
        results = {"metrics": metrics}
        return _only(
            _run(self.SCOPE, pd.DataFrame(), results=results), "denominator_count"
        )

    def test_one_material_denominator_counts_when_no_step_is_marked(self) -> None:
        metrics = {
            "m": {
                "material": {
                    "aggregation": "ratio",
                    "numerator": 1,
                    "denominator": 1000,
                }
            },
            "s": {"material": {"aggregation": "sum", "total": 7}},
        }
        result = self._from_metrics(metrics)
        assert result.outcome is HELD and result.observed == {"count": 1000}

    def test_mean_and_count_materials_give_their_count(self) -> None:
        metrics = {
            "a": {"material": {"aggregation": "mean", "total": 1, "count": 1000}},
            "b": {"material": {"aggregation": "count", "count": 1000}},
        }
        assert self._from_metrics(metrics).outcome is HELD

    def test_two_different_denominators_are_not_one_count(self) -> None:
        metrics = {
            "a": {"material": {"aggregation": "count", "count": 1000}},
            "b": {"material": {"aggregation": "count", "count": 900}},
        }
        assert self._from_metrics(metrics).outcome is BROKEN

    def test_an_invalid_material_is_ignored(self) -> None:
        metrics = {
            "a": {"material": {"aggregation": "ratio"}},
            "b": {"material": {"aggregation": "count", "count": 1000}},
            "c": "not a metric",
        }
        assert self._from_metrics(metrics).outcome is HELD

    def test_a_marked_step_wins_over_materials(self) -> None:
        steps = (_step(5, 1000, mark="denominator"),)
        results = {"metrics": {"a": {"material": {"aggregation": "count", "count": 5}}}}
        out = _run(self.SCOPE, pd.DataFrame(), steps=steps, results=results)
        assert _only(out, "denominator_count").outcome is HELD

    @pytest.mark.parametrize("results", [None, {}, {"metrics": []}, "text"])
    def test_nothing_to_count_with_breaks(self, results: object) -> None:
        out = _run(self.SCOPE, pd.DataFrame(), results=results)
        result = _only(out, "denominator_count")
        assert result.outcome is BROKEN and result.observed == {}


class TestDeclaredButNothingToCheckItWith:
    def test_a_missing_column_breaks_and_never_raises(self) -> None:
        scope = _scope(
            grain_keys=["gone"],
            period_column="gone",
            period_start=date(2026, 1, 1),
            ranges={"gone": {"min": 0}},
        )
        out = _run(scope, pd.DataFrame({"a": [1]}))
        assert [
            r.outcome
            for rs in out.values()
            for r in rs
            if r.kind
            in {"grain_unique", "grain_no_missing", "period_within", "value_range"}
        ] == [BROKEN] * 4
        assert all(
            r.observed == {} for rs in out.values() for r in rs if r.outcome is BROKEN
        )
        assert _only(out, "grain_no_missing").label == "gone"

    def test_a_table_that_is_not_a_frame_breaks(self) -> None:
        out = _run(_scope(grain_keys=["a"]), [1, 2, 3])
        assert _only(out, "grain_unique").outcome is BROKEN
        assert _only(out, "grain_no_missing").outcome is BROKEN

    def test_a_check_that_raises_breaks(self) -> None:
        # A duplicated column name makes df["a"] a frame, not a column.
        df = pd.DataFrame([[1, 2]], columns=["a", "a"])
        out = _run(_scope(ranges={"a": {"min": 0}}), df)
        assert _only(out, "value_range").outcome is BROKEN


class TestTheModule:
    def test_every_label_is_a_declared_name_or_empty(self) -> None:
        scope = _scope(
            grain_keys=["a"],
            period_column="t",
            period_start=date(2026, 1, 1),
            ranges={"x": {"min": 0}},
        )
        df = pd.DataFrame({"a": ["secret"], "t": ["secret"], "x": ["secret"]})
        out = evaluate_declared(scope, df_clean=df, raw_rows=1, steps=(), results=None)
        assert {r.label for r in out} <= {"", "a", "t", "x"}

    def test_it_is_deterministic(self) -> None:
        scope = _scope(grain_keys=["a"], ranges={"a": {"max": 1}})
        df = pd.DataFrame({"a": [1, 1, 2]})
        first = evaluate_declared(
            scope, df_clean=df, raw_rows=3, steps=(), results=None
        )
        second = evaluate_declared(
            scope, df_clean=df, raw_rows=3, steps=(), results=None
        )
        assert first == second

    def test_it_reads_no_data_source(self) -> None:
        """US-1 AC 4: the evaluation opens no file and connects to nothing."""
        scope = _scope(
            grain_keys=["a"],
            period_column="t",
            period_end=date(2026, 1, 31),
            ranges={"a": {"min": 0}},
            max_dropped_share=0.5,
            denominator_count={"expected": 2, "tolerance": 0.0},
        )
        df = pd.DataFrame({"a": [1, 2], "t": ["2026-01-01", "2026-01-02T10:00"]})
        steps = (_step(2, 2, mark="denominator"),)
        evaluate_declared(scope, df_clean=df, raw_rows=2, steps=steps, results=None)
        seen: list[str] = []
        watching = True

        def watch(event: str, _args: object) -> None:
            if watching and event in ("open", "socket.connect", "subprocess.Popen"):
                seen.append(event)

        sys.addaudithook(watch)  # a hook cannot be removed: the flag turns it off
        try:
            evaluate_declared(scope, df_clean=df, raw_rows=2, steps=steps, results=None)
        finally:
            watching = False
        assert seen == []
